import type { Token } from './types';

const SPACE = /\s+/g;
const QUOTE = /"import x from 'y'"/;
export function tokenize(text: string): Token[] {
  const ratio = text.length / 2 / 1;
  return text.split(SPACE).map((value) => ({ kind: value.match(QUOTE) ? 'quote' : 'word', value, ratio }));
}
