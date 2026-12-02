'use strict';
const path = require('path');
const helper = require('./helper.cjs');
const dynamicName = './helper' + '.cjs';
const late = require(dynamicName);
const resolved = require.resolve('./helper.cjs');
module.exports = { path, helper, late, resolved };
