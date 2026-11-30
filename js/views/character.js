/* 캐릭터: 실험체 가이드(표본 기준 + 내 기록 맞춤 지침) → 캐릭터별, 캐릭터·무기별, 숙련, 사거리 */
(() => {
  const { el, fmtN, fmtP } = UI;
  const { S, filtered } = ERV;
  const H = ERV.helpers;
  const sgn = (x, d = 2) => x == null ? '-' : (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x).toFixed(d);

  // ---- 가이드
  function picker(G, codes, current) {
    const mineCount = {}; G.filter(g => g.mode === 3).forEach(g => { mineCount[g.characterNum] = (mineCount[g.characterNum] || 0) + 1; });
    const name = c => Analysis.charName(c, ERV.ref().meta);
    const played = codes.filter(c => mineCount[c]).sort((a, b) => mineCount[b] - mineCount[a]);
    const rest = codes.filter(c => !mineCount[c]).sort((a, b) => name(a).localeCompare(name(b), 'ko'));
    const sel = el('select', { 'aria-label': '실험체 고르기', onchange: e => { location.hash = '#/character/' + e.target.value; } }, [
      played.length ? el('optgroup', { label: '내가 한 캐릭터' }, played.map(c => el('option', { value: c, selected: c === current }, `${name(c)} · ${mineCount[c]}판`))) : null,
      el('optgroup', { label: '다른 캐릭터' }, rest.map(c => el('option', { value: c, selected: c === current }, name(c))))
    ]);
    return el('label', { class: 'cg-pick' }, ['실험체', sel]);
  }
  const confChip = s => el('span', { class: 'conf' + (s >= 2 ? ' hi' : '') }, s >= 2 ? '확실' : s >= 1 ? '참고' : '차이 작음');

  // ---- 나의 플레이 리포트
  function reportCard(c, code, L, rp) {
    const name = Analysis.charName(code, ERV.ref().meta), r = CharGuide.report(c, L, rp, name), D = CharGuide.DIM;
    const bandName = ({ low: '아이언~실버', mid: '골드~플래티넘', high: '다이아몬드 이상' })[r.band] || '';
    const body = [];
    if (r.verdict) {
      const v = r.verdict, plus = v.net >= 0;
      body.push(el('div', { class: 'rp-verdict ' + (plus ? 'pos' : 'neg') }, [
        el('div', { class: 'rp-big num' }, (plus ? '+' : '−') + Math.abs(v.net).toFixed(1)),
        el('div', {}, [el('b', {}, `${name}로 최근 ${r.me.n}판, 판당 ${plus ? '양전' : '음전'}입니다.`),
          el('p', {}, `같은 구간(${bandName}) ${name} 평균은 판당 ${v.avgNet >= 0 ? '+' : '−'}${Math.abs(v.avgNet).toFixed(1)}입니다. 플레이로 바꿀 수 있는 부분 중 가장 크게 차이 나는 곳은 ${v.main.name}(${v.main.diff >= 0 ? '+' : '−'}${Math.abs(v.main.diff).toFixed(1)})입니다.${v.why ? ' ' + v.why : ''}`)])
      ]));
      body.push(el('div', { class: 'rp-parts' }, v.parts.map(p => el('div', { class: 'rp-part' }, [el('span', { class: 'mu small' }, p.name), el('b', { class: 'num ' + (p.diff >= 0 ? 'pos' : 'neg') }, (p.diff >= 0 ? '+' : '−') + Math.abs(p.diff).toFixed(1)),
        el('span', { class: 'mu small num' }, `나 ${p.mine.toFixed(1)} · 평균 ${p.avg.toFixed(1)}`)]))));
    } else body.push(el('p', { class: 'mu' }, `${name} 랭크 판이 ${L.length}판입니다. 5판부터 내 플레이를 읽습니다. 아래는 같은 구간 ${name} 선수들의 특징입니다.`));
    if (r.style && r.style.length) body.push(el('div', { class: 'rp-sec' }, [el('h4', {}, `당신의 ${name}`),
      el('ul', { class: 'rp-list' }, r.style.map(x => el('li', { class: x.bad === true ? 'bad' : x.bad === false ? 'good' : '' }, [x.text + '. ', el('span', { class: 'mu small num' }, `${D[x.k].name} ${D[x.k].f(x.me)} · 평균 ${D[x.k].f(x.avg)}`)])))]));
    else if (r.verdict) body.push(el('div', { class: 'rp-sec' }, [el('h4', {}, `당신의 ${name}`), el('p', { class: 'mu' }, '같은 구간 선수와 눈에 띄게 다른 플레이 지표가 없습니다.')]));
    if (r.recipe && r.recipe.length) body.push(el('div', { class: 'rp-sec' }, [el('h4', {}, `${name}로 RP를 올린 판은 이랬습니다`),
      el('ul', { class: 'rp-list' }, r.recipe.map(x => el('li', {}, [`${D[x.k].name}: 플러스 판 `, el('b', { class: 'num' }, D[x.k].f(x.plus)), ', 마이너스 판 ', el('b', { class: 'num' }, D[x.k].f(x.minus)),
        r.keep && r.keep.includes(x.k) ? el('span', { class: 'rp-ok' }, ' 내 판도 플러스 쪽') : null]))),
      el('p', { class: 'mu small' }, `같은 구간 ${name} 표본 ${(r.P.all.n).toLocaleString('ko-KR')}판 중 RP가 오른 판 ${Math.round(r.P.plusRate * 100)}%와 나머지를 비교했습니다. 오른 판의 결과이기도 해서, 그대로 하면 오른다는 보장은 아닙니다.`)]));
    if (r.actions && r.actions.length) body.push(el('div', { class: 'rp-sec' }, [el('h4', {}, '그래서 할 일'),
      el('ol', { class: 'rp-list act' }, r.actions.map(a => el('li', {}, [el('b', {}, a.text + '.'), ' ', el('span', { class: 'mu small num' }, `${D[a.k].name} 지금 ${D[a.k].f(a.me)} → ${a.target === 'avg' ? '같은 구간 평균' : '플러스 판'} ${D[a.k].f(a.plus)}`)])))]));
    else if (r.verdict && r.recipe && r.recipe.length) body.push(el('div', { class: 'rp-sec' }, [el('h4', {}, '그래서 할 일'), el('p', {}, '올린 판의 특징 대부분에서 이미 플러스 판 쪽에 있습니다. 아래 빌드 점검을 확인하세요.')]));
    return H.card(`나의 ${name} 리포트`, body, { note: r.band ? `비교: ${bandName} ${name} 선수` : '' });
  }

  function tipsCard(c, L, rp) {
    const all = CharGuide.tips(c, L, rp, Analysis.nameOf);
    const r = Object.assign({}, all, { tips: all.tips.filter(t => t.kind === 'build') });
    if (!r.tips.length) r.tips = [{ level: 'info', title: L.length < 5 ? '판수가 더 필요합니다' : '빌드는 괜찮습니다', text: L.length < 5 ? '이 캐릭터 판이 5판 이상이면 내 빌드를 표본과 견줍니다.' : '표본에서 확실히 나은 선택을 이미 쓰고 있거나, 큰 차이가 나는 선택이 없습니다.' }];
    const cls = { warn: 'cg-tip warn', tip: 'cg-tip', good: 'cg-tip good', info: 'cg-tip info' };
    return H.card('빌드 점검', [
      el('div', { class: 'cg-tips' }, r.tips.map(t => el('div', { class: cls[t.level] }, [el('div', { class: 'cg-tip-h' }, [el('b', {}, t.title), t.sure != null && t.level !== 'info' ? el('span', { class: 'conf' + (t.sure >= 2 ? ' hi' : '') }, t.sure >= 2 ? '확실' : t.sure >= 1 ? '참고' : '판수 적음') : null]), el('p', {}, t.text)]))),
      r.bench ? el('p', { class: 'mu small' }, `비교 대상: 같은 캐릭터를 한 ${({ low: '아이언~실버', mid: '골드~플래티넘', high: '다이아몬드 이상' })[r.bench.band]} 선수 ${r.bench.n}판. 내 판은 지금 고른 모드·시즌의 랭크 판입니다.`) : null
    ], { note: L.length ? `내 판 ${L.length}판` : '내 판 없음' });
  }

  function compareCard(c, L, rp) {
    const me = CharGuide.mine(L), b = CharGuide.benchFor(c, CharGuide.bandOf(rp));
    if (!me || !b) return null;
    const rows = [['평균 등수', fmtN(me.avgRank), fmtN(b.avgRank), b.avgRank - me.avgRank], ['1등 비율', fmtP(me.win), fmtP(b.win), me.win - b.win],
      ['10분 안 탈락', fmtP(me.early), fmtP(b.early), b.early - me.early], ['판당 킬+어시', fmtN(me.ka, 1), fmtN(b.ka, 1), me.ka / b.ka - 1], ['KDA', fmtN(me.kda), fmtN(b.kda), me.kda / b.kda - 1],
      ['분당 딜', me.dpm == null ? '-' : UI.fmtI(Math.round(me.dpm)), UI.fmtI(Math.round(b.dpm)), me.dpm == null ? 0 : me.dpm / b.dpm - 1],
      ['딜 교환비', me.trade == null ? '-' : fmtN(me.trade), fmtN(b.trade), me.trade == null ? 0 : me.trade / b.trade - 1], ['시야', me.vision == null ? '-' : fmtN(me.vision, 1), fmtN(b.vision, 1), null], ['판당 데스', fmtN(me.deaths, 1), fmtN(b.deaths, 1), null]];
    return H.card('내 기록 vs 같은 캐릭터 선수', [el('div', { class: 'tbl-wrap' }, el('table', { class: 'tbl' }, [
      el('thead', {}, el('tr', {}, ['지표', '나', '같은 캐릭터 평균', ''].map((h, i) => el('th', { class: i ? 'num' : '' }, h)))),
      el('tbody', {}, rows.map(([k, a, bb, d]) => el('tr', {}, [el('td', {}, k), el('td', { class: 'num' }, a), el('td', { class: 'num mu' }, bb),
        el('td', { class: 'num ' + (d == null || Math.abs(d) < 0.05 ? 'mu' : d > 0 ? 'pos' : 'neg') }, d == null ? '' : Math.abs(d) < 0.05 ? '비슷' : d > 0 ? '좋음' : '낮음')])))
    ])), el('p', { class: 'mu small' }, '시야와 데스는 같은 등수에서 RP와 거의 관계가 없어 좋고 나쁨을 붙이지 않습니다.')], { note: `내 ${me.n}판 · 비교 ${b.n}판` });
  }

  function profileCard(c, code, G) {
    const z = c.styleZ, s = c.style, o = CharGuide.data.overall;
    const share = (label, v, zz) => el('div', { class: 'cg-share' }, [el('span', {}, label), el('span', { class: 'cg-share-bar' }, el('span', { style: { width: Math.round(Math.min(1, v) * 100 / 0.6) + '%' } })),
      el('b', { class: 'num' }, fmtP(v)), el('span', { class: 'mu small' }, zz >= 0.5 ? '많음' : zz <= -0.5 ? '적음' : '보통')]);
    const p = c.perf;
    return H.card(null, [
      el('div', { class: 'cg-head' }, [H.charIcon(code, 56), el('div', {}, [el('div', { class: 'cg-name' }, [Analysis.charName(code, ERV.ref().meta), el('span', { class: 'cg-arch' }, CharGuide.ARCH[c.arch])]),
        el('p', { class: 'mu' }, CharGuide.ARCH_TEXT[c.arch] + ` 표본 ${UI.fmtI(c.n)}판. 성향은 공식 역할이 아니라 팀 안에서 맡은 몫으로 나눈 것입니다.`)])]),
      el('div', { class: 'grid kpi k3' }, [
        H.tile('같은 티어 대비 등수', sgn(-p.rankRel, 2) + '등', Math.abs(p.rankRel) < p.rankSe * 2 ? '평균과 차이 작음' : p.rankRel < 0 ? '평균보다 높음' : '평균보다 낮음'),
        H.tile('TOP3에서 1등으로 끝낸 비율', fmtP(c.close), `전체 ${fmtP(o.close)} · 마무리 힘`),
        H.tile('10분 안 탈락', fmtP(c.early), `전체 ${fmtP(o.early)} · 초반 안정성`)]),
      el('div', { class: 'cg-shares' }, [el('div', { class: 'mu small' }, '팀 세 명 중 이 캐릭터의 몫'), share('딜', s.dmgS, z.dmgS), share('받은 피해', s.takenS, z.takenS), share('킬+어시', s.kaS, z.kaS), share('시야', s.visS, z.visS)])
    ]);
  }

  function sourceCard(c) {
    const o = CharGuide.data.overall.source, m = c.source;
    const parts = [['등수 점수', 'rankPts'], ['킬', 'killPts'], ['어시', 'astPts'], ['팀 전멸', 'elimPts']];
    const max = Math.max(...parts.map(([, k]) => Math.max(m[k], o[k])), 1);
    return H.card('이 캐릭터의 RP는 어디서 나오나', [
      el('div', { class: 'cmp-list' }, parts.map(([label, k]) => el('div', { class: 'cmp-row' }, [el('span', {}, label),
        el('span', { class: 'cmp-track' }, [el('span', { class: 'cmp-bar pos', style: { width: Math.round(Math.max(0, m[k]) / max * 100) + '%' } }), el('span', { class: 'cmp-ref', style: { left: Math.round(Math.max(0, o[k]) / max * 100) + '%' }, title: `전체 평균 ${o[k]}` })]),
        el('b', { class: 'num' }, sgn(m[k], 1)), el('span', { class: 'mu small' }, '전체 ' + sgn(o[k], 1))]))),
      el('p', { class: 'mu small' }, '판당 평균 점수(게임 안 RP, 입장료 빼기 전). 흰 눈금은 전체 캐릭터 평균.')
    ]);
  }

  function driverCard(c) {
    const o = CharGuide.data.overallDrivers;
    return H.card('이 캐릭터에서 무엇이 성적을 가르나', [
      el('div', { class: 'cg-drivers' }, c.drivers.map(d => {
        const info = CharGuide.DRIVER[d.key], diff = d.r == null || o[d.key] == null ? null : d.r - o[d.key];
        return el('div', { class: 'cg-driver' }, [el('div', {}, [el('b', {}, info.name), el('p', { class: 'mu small' }, info.text)]), el('b', { class: 'num' }, CharGuide.fmtR(d.r)),
          el('span', { class: 'mu small' }, `전체 ${CharGuide.fmtR(o[d.key])}` + (diff == null || Math.abs(diff) < 0.05 ? '' : diff * Math.sign(o[d.key] || 1) > 0 ? ' · 이 캐릭터에서 더 중요' : ' · 이 캐릭터에서 덜 중요'))]);
      })),
      el('p', { class: 'mu small' }, '순위 상관(−1~+1). 같은 티어(킬+어시는 같은 등수·티어) 선수끼리 비교했습니다. 이 캐릭터 판이 적으면 같은 성향 캐릭터 평균 쪽으로 당겨 잡았습니다. 생존 시간 때문에 저절로 커지는 지표는 뺐습니다.')
    ]);
  }

  function buildCard(title, opts, kind, fallback) {
    if (!opts || !opts.length) return H.card(title, [H.empty('표본에서 20판 넘게 나온 선택이 없습니다.')]);
    const name = code => Analysis.nameOf(kind, code) || `${fallback} ${code}`;
    return H.card(title, [el('div', { class: 'tbl-wrap' }, el('table', { class: 'tbl compact' }, [
      el('thead', {}, el('tr', {}, ['선택', '판수', '비율', '평균 등수', '다른 선택보다', ''].map((h, i) => el('th', { class: i ? 'num' : '' }, h)))),
      el('tbody', {}, opts.map(o => el('tr', {}, [el('td', {}, name(o.code)), el('td', { class: 'num' }, UI.fmtI(o.n)), el('td', { class: 'num' }, fmtP(o.share)), el('td', { class: 'num' }, fmtN(o.avgRank)),
        el('td', { class: 'num ' + (o.rankDiff == null ? 'mu' : o.rankDiff < 0 ? 'pos' : 'neg') }, o.rankDiff == null ? '비교 대상 부족' : (o.rankDiff < 0 ? '+' : '−') + Math.abs(o.rankDiff).toFixed(2) + '등'),
        el('td', { class: 'num' }, o.rankDiff == null ? null : confChip(o.sure))])))
    ]))]);
  }

  function guide(v, G, param) {
    const box = el('div', { class: 'stack' }, [H.skeleton([120, 220])]);
    v.appendChild(H.group('GUIDE', '실험체 가이드', [box], el('span', { class: 'mu small' }, '이번 시즌 랭크 표본 기준')));
    CharGuide.load().then(d => {
      box.innerHTML = '';
      const codes = Object.keys(d.chars).map(Number);
      const ranked = G.filter(g => g.mode === 3);
      const counts = {}; ranked.forEach(g => { counts[g.characterNum] = (counts[g.characterNum] || 0) + 1; });
      const mostPlayed = Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([c]) => Number(c)).find(c => d.chars[c]);
      const code = d.chars[Number(param)] ? Number(param) : mostPlayed || codes.sort((a, b) => d.chars[b].n - d.chars[a].n)[0];
      const c = d.chars[code], L = ranked.filter(g => g.characterNum === code), tier = ranked.length ? H.myTier(ranked) : null;
      const cmp = compareCard(c, L, tier && tier.rp);
      box.append(
        el('div', { class: 'cg-bar' }, [picker(G, codes, code), el('span', { class: 'mu small' }, `표본 ${UI.fmtI(d.games)}판 (${d.from} ~ ${d.to}) · 선수 기록 ${UI.fmtI(d.rows)}줄 · 밸런스 패치가 나오면 다시 잽니다`)]),
        reportCard(c, code, L, tier && tier.rp),
        el('div', { class: 'grid two top' }, [profileCard(c, code, G), tipsCard(c, L, tier && tier.rp)]),
        cmp ? el('div', { class: 'grid two top' }, [cmp, sourceCard(c)]) : el('div', { class: 'grid two top' }, [sourceCard(c), driverCard(c)]),
        cmp ? driverCard(c) : null,
        el('div', { class: 'grid two top' }, [buildCard('코어 특성', c.cores, 'traits', '특성'), buildCard('무기', c.weapons, 'weapons', '무기')]),
        el('div', { class: 'grid two top' }, [buildCard('전술 스킬', c.tactical, 'tactical', '전술'), buildCard('시작 지역', c.areas, 'areas', '지역')]),
        el('p', { class: 'mu small' }, '"다른 선택보다"는 같은 캐릭터에서 그 선택을 한 판과 안 한 판의 평균 등수 차이입니다. 잘하는 사람이 고르는 선택일 수도 있어서 원인으로 단정하지는 않습니다. 확실 = 오차의 2배를 넘음, 참고 = 1배를 넘음.')
      );
    }).catch(e => { box.innerHTML = ''; box.appendChild(H.card(null, [H.failed('실험체 가이드', e, () => ERV.route())])); });
  }

  function render(v, param) {
    const G = filtered(S.games);
    v.appendChild(el('div', { class: 'page-head' }, [el('h1', {}, '캐릭터'), el('span', { class: 'mu' }, `${H.metric().label} 순 · 흐린 줄 = 10판 미만이라 참고만`)]));
    guide(v, G, param);
    if (!G.length) { v.appendChild(H.noGames()); return; }
    v.appendChild(H.group('MINE', '내 캐릭터 기록', [
      H.card('캐릭터별', [H.statTable(H.rankRows(Analysis.byCharacter(G)), '캐릭터')]),
      el('div', { class: 'grid two top' }, [
        H.card('캐릭터 · 무기', [H.statTable(H.rankRows(Analysis.byCharWeapon(G)), '조합')]),
        el('div', { class: 'stack' }, [
          H.card('같은 캐릭터 몇 판째인가', [H.statTable(Analysis.masteryCurve(G), '구간')], { note: '캐릭터마다 따로 센다' }),
          H.card('사거리', [H.statTable(Analysis.byRange(G), '사거리')])
        ])
      ])
    ]));
  }

  ERV.registerView({ id: 'character', label: '캐릭터', order: 20, filters: true, render });
})();
