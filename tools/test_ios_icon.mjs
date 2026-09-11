import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { validateIOSIcon } from './validate_ios_icon.mjs';

const icon = await readFile(new URL('../ios/App/App/Assets.xcassets/AppIcon.appiconset/AppIcon-512@2x.png', import.meta.url));
validateIOSIcon(icon);
const wrongSize = Buffer.from(icon);
wrongSize.writeUInt32BE(1254, 16);
assert.throws(() => validateIOSIcon(wrongSize), /width must be 1024/);
const alpha = Buffer.from(icon);
alpha[25] = 6;
assert.throws(() => validateIOSIcon(alpha), /without alpha/);
assert.throws(() => validateIOSIcon(icon.subarray(0, 40)), /Truncated/);
console.log('iOS icon regression passed: valid icon, wrong dimensions, alpha, truncation.');
