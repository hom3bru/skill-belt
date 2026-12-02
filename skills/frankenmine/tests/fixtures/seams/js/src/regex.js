const tick = /`/;
const ratio = 10 / 2 / 5;
export const after = require('./helper.cjs');
const fake = `import nope from 'nope'`;
const escaped = 'it\'s "import(\'x\')"';
export default [tick, ratio, fake, escaped];
