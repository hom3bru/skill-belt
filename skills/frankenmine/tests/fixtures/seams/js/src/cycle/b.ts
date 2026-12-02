import { total } from './a';
export const half = (n: number): number => (n > 1 ? total(n / 4) : n) / 2;
