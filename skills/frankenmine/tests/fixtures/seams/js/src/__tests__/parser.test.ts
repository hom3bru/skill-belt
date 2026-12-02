import { parse } from '../parser';
import assert from 'node:assert';
assert.deepEqual(parse(''), []);
