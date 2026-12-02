#!/usr/bin/env node
// import fake from 'comment-only';
/* import other from "block-comment";
   require('also-a-comment') */
import { parse, type Token } from './parser.js';
import type { Config } from './types';
import './polyfill';
import * as barrel from './barrel';
import Widget from './component';
import { total } from './cycle/a';
import { lazyLoad } from './dynamic.mjs';
import legacy = require('./legacy.cjs');
import fs from 'node:fs';
import { z } from '@scope/pkg/sub';
import missing from './does-not-exist';
import internal from '#internal/thing';
import { alias } from '@/lib/alias';
import { after } from './regex.js';
import { apply } from './shadow';
import { Decorated } from './decorated';

const note = "import fake2 from 'string-only'";
const meta = import.meta.url;
const obj = { import: 'not-an-import', require: 'nope' };
obj.import('also-not');

export function main(config: Config): Token[] {
  const all = [barrel, Widget, total, lazyLoad, legacy, fs, z, missing, internal, alias, after, apply, Decorated, note, meta];
  return parse(String(config)).concat(all as never[]);
}
