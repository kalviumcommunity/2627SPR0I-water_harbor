import test from 'node:test';
import assert from 'node:assert/strict';
import {
  DEFAULT_WHATSAPP_PREFILL_MESSAGE,
  normalizeWhatsAppPhone,
  buildWhatsAppChatUrl,
  getWhatsAppConfig,
} from '../src/lib/whatsapp.js';

test('normalizeWhatsAppPhone accepts E.164 formatted numbers and strips formatting', () => {
  assert.equal(normalizeWhatsAppPhone('+91 98765 43210'), '919876543210');
  assert.equal(normalizeWhatsAppPhone('1-415-555-2671'), '14155552671');
  assert.equal(normalizeWhatsAppPhone('  919876543210  '), '919876543210');
});

test('normalizeWhatsAppPhone rejects empty, placeholder, too-short, or all-zero values', () => {
  assert.equal(normalizeWhatsAppPhone(''), null);
  assert.equal(normalizeWhatsAppPhone('   '), null);
  assert.equal(normalizeWhatsAppPhone(null), null);
  assert.equal(normalizeWhatsAppPhone('YOUR_NUMBER_HERE'), null);
  assert.equal(normalizeWhatsAppPhone('+91-XXXX-XXXXXX'), null);
  assert.equal(normalizeWhatsAppPhone('0000000000'), null);
  assert.equal(normalizeWhatsAppPhone('12345'), null);
  assert.equal(normalizeWhatsAppPhone('1234567890123456'), null);
});

test('buildWhatsAppChatUrl generates valid wa.me link with encoded prefill message', () => {
  const url = buildWhatsAppChatUrl('+91 98765 43210', 'Block 1 Floor 1 - No water');
  assert.equal(
    url,
    'https://wa.me/919876543210?text=Block%201%20Floor%201%20-%20No%20water'
  );
  assert.equal(buildWhatsAppChatUrl('', 'Block 1 Floor 1 - No water'), null);
});

test('getWhatsAppConfig returns unconfigured state when env variable is absent', () => {
  const cfg = getWhatsAppConfig({});
  assert.equal(cfg.isConfigured, false);
  assert.equal(cfg.phoneDigits, null);
  assert.equal(cfg.chatUrl, null);
  assert.equal(cfg.prefillMessage, DEFAULT_WHATSAPP_PREFILL_MESSAGE);
});

test('getWhatsAppConfig reads configured phone and optional message from env', () => {
  const cfg = getWhatsAppConfig({
    VITE_WHATSAPP_REPORT_NUMBER: '+91 98765 43210',
    VITE_WHATSAPP_DEFAULT_MESSAGE: 'Block 2 Floor 1 - Low pressure',
  });
  assert.equal(cfg.isConfigured, true);
  assert.equal(cfg.phoneDigits, '919876543210');
  assert.equal(
    cfg.chatUrl,
    'https://wa.me/919876543210?text=Block%202%20Floor%201%20-%20Low%20pressure'
  );
});
