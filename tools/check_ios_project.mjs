import { access, readFile } from 'node:fs/promises';
import { resolve } from 'node:path';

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
console.log('iOS project check passed (Capacitor project, permissions, bundle id).');
