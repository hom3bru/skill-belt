import { tokenize } from './lexer';
import type { Token } from './types';

export function parse(text: string): Token[] {
  return tokenize(text).filter((t) => t.kind !== 'space');
}
