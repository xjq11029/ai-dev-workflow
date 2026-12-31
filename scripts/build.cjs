// Rebuild the published examples, or export a private contract to a new directory.
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { Resvg } = require('@resvg/resvg-js');
const root = path.resolve(__dirname, '..');
const skill = path.join(root, 'skills', 'fitd');
const args = process.argv.slice(2);
if (![0, 2].includes(args.length)) throw Error('使用方式：node scripts/build.cjs [输入.json 新输出目录]');
const custom = args.length === 2;
const input = custom ? path.resolve(args[0]) : path.join(skill, 'assets', 'example.json');
const published = path.join(root, 'assets');
const parent = path.join(root, '.fitd-build');
if (!custom) fs.mkdirSync(parent, { recursive: true });
const out = custom ? path.resolve(args[1]) : fs.mkdtempSync(path.join(parent, 'preview-'));
if (custom && fs.existsSync(out)) throw Error('请使用新的输出目录，避免覆盖已有结果');
execFileSync(process.env.FITD_PYTHON || 'python', ['-B', '-X', 'utf8', path.join(skill, 'scripts', 'render.py'), input, out], {stdio:'inherit'});
const charts = fs.readdirSync(out).filter(n => n.endsWith('.svg'));
const staticFiles = custom ? [] : ['design.svg', 'sequence.svg', 'workflow.svg'];
if (!charts.includes('overview.svg') || !charts.includes('matrix.svg') || charts.length < 3) throw Error('未生成完整的 FITD');
if (!custom && (!charts.includes('F-003.svg') || charts.length !== 3)) throw Error('仓库示例应为 F-003，其他输入请使用自定义导出');
const windows = process.env.WINDIR;
const fontFiles = [
  ...(windows ? ['msyh.ttc','msyhbd.ttc','simhei.ttf','simsun.ttc'].map(n => path.join(windows,'Fonts',n)) : []),
  '/System/Library/Fonts/PingFang.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
].filter(n => fs.existsSync(n));
const family = process.env.FITD_FONT || (windows ? 'Microsoft YaHei' : process.platform === 'darwin' ? 'PingFang SC' : 'Noto Sans CJK SC');
for (const file of [...charts, ...staticFiles]) {
  const xml = fs.readFileSync(path.join(charts.includes(file) ? out : published, file), 'utf8');
  const image = new Resvg(xml, {background:'#ffffff',fitTo:{mode:'zoom',value:2},font:{loadSystemFonts:true,fontFiles,defaultFontFamily:family,sansSerifFamily:family}}).render();
  if (image.width < 1 || image.height < 1) throw Error('图片为空：'+file);
  const png = file.replace(/\.svg$/, '.png');
  fs.writeFileSync(path.join(out, png), image.asPng(), {flag:'wx'});
  console.log(png, image.width, image.height);
}
if (!custom) {
  // 复用技能入口，发布可直接离线查看的多功能分支示例。
  const shared = path.join(out, 'shared');
  execFileSync(process.env.FITD_PYTHON || 'python', ['-B', '-X', 'utf8', path.join(skill, 'scripts', 'render.py'),
    path.join(skill, 'assets', 'shared.json'), shared, '--strict', '--html'], {stdio: 'inherit'});
  fs.copyFileSync(path.join(shared, 'index.html'), path.join(published, 'shared.html'));
  for (const file of fs.readdirSync(out)) {
    if (file === 'shared') continue;
    if (!/^(?:overview|matrix|F-003)\.(?:png|svg)$|^(?:design|sequence|workflow)\.png$/.test(file)) throw Error('意外的文件：'+file);
    fs.copyFileSync(path.join(out, file), path.join(published, file));
  }
}
