import { access, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..');
const requiredFiles = [
  'capacitor.config.json',
  'prototypes/index.html',
  'prototypes/p01-eating-path/index.html',
  'prototypes/p02-version-non-destructive/index.html',
  'prototypes/p03-tutorial-workbench/index.html',
  'prototypes/records/index.html',
  'prototypes/profile/index.html',
  'prototypes/shared/ai-config.js',
  'prototypes/shared/ai-direct.js',
  'prototypes/shared/back-navigation.js',
  'prototypes/shared/cooking-mode/index.html',
  'prototypes/shared/data-management/index.html',
  'output/logo/food-cook-logo.png',
  'android/app/src/main/java/com/foodcook/app/MainActivity.java',
  'android/app/src/main/AndroidManifest.xml',
  'tools/check_android_apk.ps1',
  'tools/run_android_emulator.ps1',
  'tools/test_ai_config.mjs',
  'tools/test_ai_direct.mjs',
  'tools/test_back_navigation.mjs',
  'tools/test_recipe_response_parser.mjs'
];

for (const relativePath of requiredFiles) {
  await access(resolve(root, relativePath));
}

const entry = await readFile(resolve(root, 'prototypes/index.html'), 'utf8');
if (!entry.includes("p01-eating-path/index.html")) {
  throw new Error('Mobile entry must route to the P-01 eating path.');
}

const config = JSON.parse(await readFile(resolve(root, 'capacitor.config.json'), 'utf8'));
if (config.webDir !== 'prototypes' || config.appId !== 'com.foodcook.app' || config.server?.androidScheme !== 'https') {
  throw new Error('Capacitor config is missing the expected app id or web directory.');
}
if (config.server?.url || config.server?.cleartext === true || config.android?.allowMixedContent === true) {
  throw new Error('The distributable app must not contain a dev server URL or relaxed cleartext settings.');
}
if (config.plugins?.CapacitorHttp?.enabled !== true) {
  throw new Error('The distributable app must enable native HTTP for direct AI requests on Android.');
}

const eatingPath = await readFile(resolve(root, 'prototypes/p01-eating-path/index.html'), 'utf8');
const profile = await readFile(resolve(root, 'prototypes/profile/index.html'), 'utf8');
const records = await readFile(resolve(root, 'prototypes/records/index.html'), 'utf8');
const dataManagement = await readFile(resolve(root, 'prototypes/shared/data-management/index.html'), 'utf8');
const aiConfig = await readFile(resolve(root, 'prototypes/shared/ai-config.js'), 'utf8');
const proxy = await readFile(resolve(root, 'tools/vision_proxy_server.py'), 'utf8');
if (!eatingPath.includes("window.location.protocol === 'http:' ? '/api/recipe-discovery' : ''")) {
  throw new Error('Recipe discovery must default to the same-origin API only on the HTTP development server.');
}
if (!eatingPath.includes("contentType.includes('application/json')") || !eatingPath.includes('RECIPE_DISCOVERY_RESPONSE_INVALID')) {
  throw new Error('Recipe discovery must reject Capacitor HTML fallbacks instead of reporting no results.');
}
if (eatingPath.includes('10.0.2.2') || /sk-[A-Za-z0-9_-]{12,}/.test(eatingPath)) {
  throw new Error('Production web assets must not contain an emulator address or API key.');
}
if (!eatingPath.includes('../shared/ai-config.js') || !eatingPath.includes('../shared/ai-direct.js') || !profile.includes('../shared/ai-config.js')) {
  throw new Error('P-01 and the profile page must load the shared AI configuration module.');
}
for (const label of ['settings-panel', '操作说明', '语言', '声音', '主题', '数据和帮助', '问题 / Bug 反馈']) {
  if (!profile.includes(label)) throw new Error(`Profile settings are missing: ${label}`);
}
if (!profile.includes('settings-icon') || !profile.includes('fill-rule="evenodd"')) {
  throw new Error('Profile settings must use the standard filled gear icon.');
}
if (!profile.includes('-webkit-tap-highlight-color: transparent') || !profile.includes('settingsPanel?.addEventListener')) {
  throw new Error('Profile interactions must suppress default tap highlight and sync settings state.');
}
for (const label of ['发现更多菜谱', '正在为你整理菜谱', '菜谱发现记录']) {
  if (!eatingPath.includes(label) && !profile.includes(label) && !records.includes(label)) throw new Error(`Recipe discovery copy is missing: ${label}`);
}
if (eatingPath.includes('联网找菜品') || eatingPath.includes('联网找菜')) {
  throw new Error('Recipe discovery UI must not expose the technical wording “联网找菜”.');
}
if (eatingPath.includes('服务端 .env') || eatingPath.includes('视觉识别服务暂时不可用') || eatingPath.includes('搜索服务暂时不可用')) {
  throw new Error('P-01 customer-facing status copy must not expose server or implementation wording.');
}
if (!profile.includes('AI 服务地址') || !profile.includes('访问密钥') || !profile.includes('ai-config-advanced') || !profile.includes('连接说明')) {
  throw new Error('Profile AI settings must present friendly labels and hide endpoint details behind advanced connection help.');
}
if (!profile.includes('没有 AI 服务可留空')) {
  throw new Error('Profile AI settings should make the no-service path explicit.');
}
if (profile.includes('API Key') || profile.includes('CORS')) {
  throw new Error('Profile customer-facing AI settings must not expose implementation labels.');
}
if (!eatingPath.includes('FoodCookMotion?.notify?.') || eatingPath.includes('window.alert(')) {
  throw new Error('P-01 unsupported input feedback must use the shared non-modal notice.');
}
if (profile.includes('来源待确认')) {
  throw new Error('Profile recipe cards must not expose unresolved source noise.');
}
if (dataManagement.includes('API Key')) {
  throw new Error('Data backup help must use the customer-facing “访问密钥” wording.');
}
const tutorialWorkbench = await readFile(resolve(root, 'prototypes/p03-tutorial-workbench/index.html'), 'utf8');
const cookingMode = await readFile(resolve(root, 'prototypes/shared/cooking-mode/index.html'), 'utf8');
const p02 = await readFile(resolve(root, 'prototypes/p02-version-non-destructive/index.html'), 'utf8');
const backNavigation = await readFile(resolve(root, 'prototypes/shared/back-navigation.js'), 'utf8');
if (!eatingPath.includes('../shared/back-navigation.js') || !p02.includes('../shared/back-navigation.js') || !tutorialWorkbench.includes('../shared/back-navigation.js') || !cookingMode.includes('../back-navigation.js') || !backNavigation.includes('FoodCookBackNavigation')) {
  throw new Error('Mobile pages must load the shared back navigation bridge.');
}
if (!tutorialWorkbench.includes('自动关联材料') || tutorialWorkbench.includes('自动关联对象') || !cookingMode.includes('按这一步的材料完成操作。')) {
  throw new Error('Tutorial and cooking customer copy must use material wording and friendly fallbacks.');
}
if (/sk-[A-Za-z0-9_-]{12,}/.test(profile) || /sk-[A-Za-z0-9_-]{12,}/.test(aiConfig)) {
  throw new Error('Production web assets must not contain an API key.');
}
if (!proxy.includes('request_api_key(self)') || !proxy.includes('Content-Type, Authorization')) {
  throw new Error('The local AI proxy must accept a per-request Bearer key and CORS preflight.');
}

const androidManifest = await readFile(resolve(root, 'android/app/src/main/AndroidManifest.xml'), 'utf8');
if (/usesCleartextTraffic\s*=\s*["']true["']/i.test(androidManifest)) {
  throw new Error('The distributable Android manifest must not permanently enable cleartext traffic.');
}
const mainActivity = await readFile(resolve(root, 'android/app/src/main/java/com/foodcook/app/MainActivity.java'), 'utf8');
for (const marker of ['FoodCookBackNavigation', 'canGoBack()', 'OnBackPressedCallback', 'getOnBackPressedDispatcher']) {
  if (!mainActivity.includes(marker)) throw new Error(`Android back handling is missing: ${marker}`);
}
const brandGenerator = await readFile(resolve(root, 'tools/generate_android_brand_assets.py'), 'utf8');
const launcherBackground = await readFile(resolve(root, 'android/app/src/main/res/values/ic_launcher_background.xml'), 'utf8');
if (!brandGenerator.includes('MASTER_LOGO') || !brandGenerator.includes('fitted_logo') || !launcherBackground.includes('#FFFDF9')) {
  throw new Error('Android brand assets must be generated from the approved transparent logo.');
}

console.log(`Mobile asset check passed (${requiredFiles.length} required files).`);
