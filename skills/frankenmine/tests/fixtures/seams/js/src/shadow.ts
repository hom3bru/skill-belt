import { parseAmount } from './money';

let count = 0;
export function total(values: string[]): number {
  count += 1;
  return values.map((v) => parseAmount(v)).reduce((a, b) => a + b, 0);
}
export function apply(parseAmount: (v: string) => number, value: string): number {
  return parseAmount(value);
}
