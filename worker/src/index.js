// ER Vision 서버 (Cloudflare Workers + D1). 요청: ?action=이름 (+ Authorization: Bearer 세션), 응답: { ok, data | error }
// 기능별 코드는 src/features/*.js 에서 ext 고리에 등록한다.
import { ext } from './ext.js';
import { startLogin, finishLogin, sessionUser, loginsReady, allowedOrigins, linkStart, unlinkLogin } from './auth.js';
import { CORS, sendRaw, okObj, fail, toInt } from './util.js';
import { DATA_V } from './er-api.js';
import { makeCtx, withLock, kvGet, kvPut, settings, seasonStats, lookupUid, refreshMeta } from './store.js';
import {
  ownerUid,
  ownerRefresh,
  pendingOwner,
  workJob,
  deepLookup,
  jobStatus,
  quickLookup,
  historyLookup,
  ownerHistory
} from './collect.js';
import { quota, deleteAccount, importData, bootstrap, saveTiers } from './user.js';
import { guestLookup, guestHistory } from './guest.js';
import './features/companions.js';
import './features/notes.js';

const VERSION = 'v0.7.10';
const OWNER_REFRESH_MS = 6 * 3600 * 1000;
const META_REFRESH_MS = 24 * 3600 * 1000;
const MAX_SEASONS = 8;
const ACTIVE_MS = 60 * 86400 * 1000;
const CACHE_KEEP_MS = 30 * 86400 * 1000; // 닉네임 조회로 받은 남의 경기는 마지막 조회 뒤 30일만 둔다   // 60일 안에 들어온 사람만 자동 수집 (게임 API는 90일까지만 보관)

// 브라우저가 다른 사이트에서 이 서버를 부를 때는 우리 사이트(SITE_ORIGINS)만 응답을 읽을 수 있게 한다.
// Origin 이 없는 요청(주소창, 서버끼리)은 그대로 둔다.
function withOrigin(request, env, res) {
  const origin = request.headers.get('Origin');
  if (!origin || !allowedOrigins(env).includes(origin)) return res;
  const out = new Response(res.body, res);
  out.headers.set('Access-Control-Allow-Origin', origin);
  out.headers.append('Vary', 'Origin');
  return out;
}

async function handle(request, env) {
  if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: CORS });
  const url = new URL(request.url);
  if (url.pathname === '/auth/callback') return finishLogin(env, env.DB, url);
  const start = url.pathname.match(/^\/auth\/([a-z]+)$/);
  if (start) return startLogin(env, env.DB, url, start[1]);
  const p = Object.fromEntries(url.searchParams);
  if (request.method === 'POST') {
    try {
      Object.assign(p, JSON.parse(await request.text()));
    } catch {
      /* 본문 없음 */
    }
  }
  const action = p.action || 'ping';
  if (action === 'ping') {
    const logins = loginsReady(env);
    return sendRaw(
      JSON.stringify({ ok: true, version: VERSION, backend: 'worker', loginReady: Object.values(logins).some(Boolean), logins })
    );
  }
  const ctx = makeCtx(env);
  if (ext.publicActions[action]) return ext.publicActions[action](ctx, p);

  const u = await sessionUser(ctx.db, request, p);
  const nick = String(p.nickname || '').trim();
  if (!u) {
    if (action === 'lookup') return guestLookup(ctx, request, nick);
    if (action === 'seasonHistory' && nick) return guestHistory(ctx, request, nick);
    return fail('로그인이 필요합니다.', { needLogin: true });
  }
  ctx.user = u;
  const admin = () => {
    if (!u.is_admin) throw new Error('관리자만 쓸 수 있습니다.');
  };
  switch (action) {
    case 'bootstrap':
      return bootstrap(ctx, u);
    case 'seasonStats':
      return okObj(
        u.nickname ? await seasonStats(ctx, await ownerUid(ctx, u), Math.min(Math.max(toInt(p.limit, MAX_SEASONS), 1), MAX_SEASONS)) : []
      );
    case 'refresh':
      return okObj(
        await withLock(
          ctx,
          'owner:' + u.id,
          90000,
          () => ownerRefresh(ctx, u),
          async () => ({ added: 0, remaining: await pendingOwner(ctx, u), busy: true })
        )
      );
    case 'lookup':
      return okObj(await quickLookup(ctx, nick, quota(ctx, u, 'quick')));
    // 닉네임을 주면 그 사람(조회 횟수에 센다), 없으면 내 계정
    case 'seasonHistory':
      return okObj(
        nick
          ? await historyLookup(ctx, nick, quota(ctx, u, 'quick'))
          : u.nickname
            ? await ownerHistory(ctx, u)
            : { items: [], seasons: 0, empty: 0, partial: false }
      );
    case 'deep':
      return deepLookup(ctx, nick, p.force === '1' || p.force === true, quota(ctx, u, 'deep'));
    case 'jobStatus':
      return jobStatus(ctx, nick);
    case 'import':
      return okObj(await importData(ctx, u, String(p.kind || ''), p.items, { needDetail: p.needDetail === true || p.needDetail === '1' }));
    case 'setOwner': {
      if (!nick) throw new Error('닉네임을 입력하세요.');
      const uid = await lookupUid(ctx, nick);
      await ctx.db
        .prepare("UPDATE users SET nickname = ?, uid = ?, list_next = '', last_fetch_ms = 0 WHERE id = ?")
        .bind(nick, uid, u.id)
        .run();
      return okObj({ nickname: nick });
    }
    case 'linkStart':
      return okObj(await linkStart(ctx.db, u, String(p.provider || '')));
    case 'unlinkLogin':
      return okObj(await unlinkLogin(ctx.db, u, String(p.provider || '')));
    case 'logout':
      await ctx.db.prepare('DELETE FROM sessions WHERE token_hash = ?').bind(u.tokenHash).run();
      return okObj({ loggedOut: true });
    case 'deleteAccount':
      return okObj(await deleteAccount(ctx, u));
    case 'refreshMeta':
      admin();
      return okObj(await refreshMeta(ctx));
    case 'setTiers':
      admin();
      return okObj(await saveTiers(ctx, p.tiers));
    default:
      if (ext.actions[action]) return okObj(await ext.actions[action](ctx, p));
      return fail('알 수 없는 action: ' + action);
  }
}

// 1분마다: 만료된 kv 정리 → 정밀 분석 대기열 → 가장 오래 수집하지 않은 사용자 한 명(형식이 낮은 경기 다시 채우기 포함) → 메타
// 하루 한 번: 오래 조회되지 않은 닉네임의 경기 캐시를 지운다. 진행 중인 정밀 분석(jobs)이나 대기 중인 것은 남긴다.
async function pruneCache(ctx) {
  const old = Date.now() - CACHE_KEEP_MS,
    stale = "SELECT nickname FROM cache_users WHERE last_fetch < ? AND status <> 'queued' AND nickname NOT IN (SELECT nickname FROM jobs)";
  await ctx.db.batch([
    ctx.db.prepare(`DELETE FROM cache_games WHERE nickname IN (${stale})`).bind(old),
    ctx.db.prepare(`DELETE FROM cache_users WHERE nickname IN (${stale})`).bind(old)
  ]);
}

async function tick(env) {
  const ctx = makeCtx(env);
  await withLock(ctx, 'tick', 55000, async () => {
    await ctx.db.prepare('DELETE FROM kv WHERE expires < ?').bind(Date.now()).run();
    if (!(await kvGet(ctx, 'prunedAt'))) {
      await pruneCache(ctx);
      await kvPut(ctx, 'prunedAt', String(Date.now()), 86400);
    }
    if (await workJob(ctx)) return;
    const now = Date.now();
    const u = await ctx.db
      .prepare(
        `SELECT * FROM users u WHERE u.nickname <> '' AND u.last_seen > ?
      AND (u.list_next <> '' OR u.data_v < ? OR u.last_fetch_ms < ? OR EXISTS (SELECT 1 FROM u_games g WHERE g.user_id = u.id AND g.detail_done = 0))
      ORDER BY u.last_fetch_ms LIMIT 1`
      )
      .bind(now - ACTIVE_MS, DATA_V, now - OWNER_REFRESH_MS)
      .first();
    if (u) {
      await withLock(ctx, 'owner:' + u.id, 90000, async () => {
        try {
          await ownerRefresh(ctx, u);
        } catch (e) {
          // 닉네임이 바뀌었거나 없어진 사람이 다른 사람의 수집을 막지 않게 순서를 뒤로 보낸다. 요청 과다(429)는 다음 실행에서 다시 시도한다.
          console.log('owner refresh error', u.id, e && e.message);
          if (e.status !== 429) await ctx.db.prepare('UPDATE users SET last_fetch_ms = ? WHERE id = ?').bind(Date.now(), u.id).run();
        }
      });
      return;
    }
    if (Date.now() - toInt((await settings(ctx)).metaAt, 0) > META_REFRESH_MS) await refreshMeta(ctx);
  }).catch(e => console.log('tick error', e && e.message));
}

export default {
  async fetch(request, env) {
    let res;
    try {
      res = await handle(request, env);
    } catch (e) {
      res = fail(String((e && e.message) || e));
    }
    return withOrigin(request, env, res);
  },
  async scheduled(event, env, ctx) {
    ctx.waitUntil(tick(env));
  }
};
