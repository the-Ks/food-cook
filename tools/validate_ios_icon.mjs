import assert from 'node:assert/strict';

// Validate the actual PNG, not only the asset catalog's declared size.
export function validateIOSIcon(png) {
  assert.ok(png.length >= 33 && png.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])), 'AppIcon must be a PNG');
  assert.equal(png.toString('ascii', 12, 16), 'IHDR', 'AppIcon missing IHDR');
  assert.equal(png.readUInt32BE(16), 1024, 'AppIcon width must be 1024');
  assert.equal(png.readUInt32BE(20), 1024, 'AppIcon height must be 1024');
  assert.equal(png[24], 8, 'AppIcon must use 8-bit RGB');
  assert.equal(png[25], 2, 'AppIcon must use RGB without alpha');
  let ended = false;
  for (let offset = 8; offset < png.length;) {
    assert.ok(offset + 12 <= png.length, 'Truncated AppIcon chunk');
    const length = png.readUInt32BE(offset);
    const type = png.toString('ascii', offset + 4, offset + 8);
    assert.ok(offset + 12 + length <= png.length, 'Truncated AppIcon data');
    assert.notEqual(type, 'tRNS', 'AppIcon must not contain transparency');
    offset += 12 + length;
    if (type === 'IEND') { ended = true; break; }
  }
  assert.ok(ended, 'AppIcon missing IEND');
}
