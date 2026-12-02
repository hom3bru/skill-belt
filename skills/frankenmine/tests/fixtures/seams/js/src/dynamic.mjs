const lang = 'en';
const notReal = `import nope from 'template-text-only'`;
export async function lazyLoad(name) {
  const lazy = await import('./lazy.mjs');
  const inner = `${(await import('./inside-template.mjs')).label}`;
  const locale = await import(`./locales/${lang}.json`);
  const plain = await import(`./plain-template.mjs`);
  const computed = await import(name);
  return [lazy, inner, locale, plain, computed, notReal];
}
