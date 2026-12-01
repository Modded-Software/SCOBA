import { test, expect } from '../fixtures.mjs';
import { source } from './source.mjs';

// The stepping base (SPEC-VIEWER 16.14, R-VIEW-140): the next choice skips
// disabled ones and stops at the first and last. The wheel and keys that
// drive it are e2e (a browser); here the choice logic only.

const stepper = () => source('src/page/ui/components/stepper.ts');

test('nextIndex steps to the next usable choice, skipping disabled ones', async () => {
  const { nextIndex } = await stepper();
  const usable = (index) => index !== 1 && index !== 3;
  // Down from 0 skips 1, takes 2.
  expect(nextIndex(0, 5, false, usable)).toBe(2);
  // Up from 4 skips 3, takes 2.
  expect(nextIndex(4, 5, true, usable)).toBe(2);
  // Up from 2 skips 1, takes 0.
  expect(nextIndex(2, 5, true, usable)).toBe(0);
});

test('nextIndex stops at the ends: null past the first or last usable choice', async () => {
  const { nextIndex } = await stepper();
  const all = () => true;
  // Negative: down from the last moves nothing.
  expect(nextIndex(4, 5, false, all)).toBeNull();
  // Negative: up from the first moves nothing.
  expect(nextIndex(0, 5, true, all)).toBeNull();
  // Negative: no usable choice at all gives null both ways.
  const none = () => false;
  expect(nextIndex(2, 5, false, none)).toBeNull();
  expect(nextIndex(2, 5, true, none)).toBeNull();
});

test('nextIndex with a disabled last choice stops at the last usable one', async () => {
  const { nextIndex } = await stepper();
  const usable = (index) => index !== 4;
  // Down from 3: 4 is disabled, no choice after, null.
  expect(nextIndex(3, 5, false, usable)).toBeNull();
  // Down from 2 takes 3.
  expect(nextIndex(2, 5, false, usable)).toBe(3);
});