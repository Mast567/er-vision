// 린터 설정: 실행하지 않아도 잡을 수 있는 실수(오타 난 변수, 안 쓰는 변수, 빠진 선언 등)를 찾는다.
// 실행: npm run lint
import js from '@eslint/js';
import globals from 'globals';

// 사이트 스크립트는 index.html 의 <script> 순서로 이어진다. 앞 파일이 만든 이름을 뒤 파일이 쓴다.
const siteGlobals = {
  UI: 'readonly',
  ERV: 'readonly',
  API: 'readonly',
  Analysis: 'readonly',
  Insight: 'readonly',
  CharGuide: 'readonly',
  Chart: 'readonly',
  ERV_CONFIG: 'readonly'
};

export default [
  { ignores: ['js/vendor/**', 'apps-script/**', 'research/**', '**/node_modules/**', 'worker/.wrangler/**'] },
  js.configs.recommended,
  {
    rules: {
      'no-unused-vars': ['error', { args: 'none', caughtErrors: 'none' }],
      'no-redeclare': ['error', { builtinGlobals: false }]
    }
  },
  { files: ['js/**/*.js'], languageOptions: { sourceType: 'script', globals: { ...globals.browser, ...siteGlobals } } },
  { files: ['worker/**/*.js'], languageOptions: { sourceType: 'module', globals: { ...globals.serviceworker } } },
  { files: ['tests/**/*.mjs', 'tools/**/*.mjs', '*.mjs'], languageOptions: { sourceType: 'module', globals: { ...globals.node } } },
  // 화면 시험: node 에서 돌지만 pg.evaluate(() => ...) 안은 브라우저에서 돈다
  {
    files: ['tests/ui/*.cjs'],
    languageOptions: { sourceType: 'commonjs', globals: { ...globals.node, ...globals.browser, ...siteGlobals } }
  }
];
