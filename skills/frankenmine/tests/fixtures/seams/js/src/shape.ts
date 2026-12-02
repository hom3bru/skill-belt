export function shape(text: string): { value: number; text: string } {
  return { value: Number(text), text };
}
