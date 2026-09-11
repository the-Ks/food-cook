import { access, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { validateIOSIcon } from './validate_ios_icon.mjs';

const root = resolve(import.meta.dirname, '..');
const required = [
  'ios/App/App.xcodeproj/project.pbxproj',
  'ios/App/App/Info.plist',
  'ios/App/App/PrivacyInfo.xcprivacy',
  'ios/App/App/AppDelegate.swift',
  'ios/App/App/public/index.html',
  'ios/App/App/public/shared/local-store.js'
];
for (const file of required) await access(resolve(root, file));
const plist = await readFile(resolve(root, 'ios/App/App/Info.plist'), 'utf8');
for (const key of ['NSCameraUsageDescription', 'NSMicrophoneUsageDescription', 'NSPhotoLibraryUsageDescription']) {
  if (!plist.includes(`<key>${key}</key>`)) throw new Error(`iOS permission missing: ${key}`);
}
const project = await readFile(resolve(root, 'ios/App/App.xcodeproj/project.pbxproj'), 'utf8');
if (!project.includes('PRODUCT_BUNDLE_IDENTIFIER = com.foodcook.app')) throw new Error('iOS bundle id mismatch');
const store = await readFile(resolve(root, 'ios/App/App/public/shared/local-store.js'), 'utf8');
if (!store.includes("getPlatform?.() === 'android'")) throw new Error('iOS must use the browser-compatible local store until a native iOS plugin is added');
const iconDir = resolve(root, 'ios/App/App/Assets.xcassets/AppIcon.appiconset');
const catalog = JSON.parse(await readFile(resolve(iconDir, 'Contents.json'), 'utf8'));
for (const icon of catalog.images) {
  if (!icon.filename || icon.size !== '1024x1024') throw new Error('Expected universal 1024x1024 AppIcon');
  validateIOSIcon(await readFile(resolve(iconDir, icon.filename)));
}
if (!catalog.images.length) throw new Error('AppIcon catalog is empty');
console.log('iOS project check passed (project, permissions, bundle id, 1024x1024 opaque RGB icon).');
