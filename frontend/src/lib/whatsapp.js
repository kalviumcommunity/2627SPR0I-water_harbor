/**
 * WhatsApp reporting URL and phone configuration helpers.
 *
 * Reads the campus WhatsApp reporting number strictly from frontend environment
 * configuration (`VITE_WHATSAPP_REPORT_NUMBER`) and never falls back to a
 * hardcoded test or placeholder number.
 */

export const DEFAULT_WHATSAPP_PREFILL_MESSAGE = 'Block 1 Floor 1 - No water';

/**
 * Normalize a configured E.164 WhatsApp phone number into digits only.
 * Returns null if the value is missing, contains letters/placeholders,
 * consists solely of repeated zeros, or falls outside E.164 length (7–15 digits).
 */
export function normalizeWhatsAppPhone(rawValue) {
  if (typeof rawValue !== 'string') return null;
  const trimmed = rawValue.trim();
  if (!trimmed) return null;

  // Reject values containing alphabetic characters (e.g. placeholder strings)
  if (/[a-zA-Z]/.test(trimmed)) return null;

  const digits = trimmed.replace(/[^\d]/g, '');
  if (digits.length < 7 || digits.length > 15) return null;
  if (/^0+$/.test(digits)) return null;

  return digits;
}

/**
 * Build a `https://wa.me/<digits>?text=<encoded>` deep link for WhatsApp chat.
 * Returns null when no valid phone number is configured.
 */
export function buildWhatsAppChatUrl(
  rawPhone,
  prefillMessage = DEFAULT_WHATSAPP_PREFILL_MESSAGE
) {
  const digits = normalizeWhatsAppPhone(rawPhone);
  if (!digits) return null;

  const message =
    typeof prefillMessage === 'string' && prefillMessage.trim()
      ? prefillMessage.trim()
      : DEFAULT_WHATSAPP_PREFILL_MESSAGE;

  return `https://wa.me/${digits}?text=${encodeURIComponent(message)}`;
}

/**
 * Read the active WhatsApp reporting configuration from Vite env variables.
 */
export function getWhatsAppConfig(env = import.meta.env) {
  const rawPhone = env?.VITE_WHATSAPP_REPORT_NUMBER ?? '';
  const rawMessage = env?.VITE_WHATSAPP_DEFAULT_MESSAGE ?? '';
  const phoneDigits = normalizeWhatsAppPhone(rawPhone);
  const prefillMessage =
    typeof rawMessage === 'string' && rawMessage.trim()
      ? rawMessage.trim()
      : DEFAULT_WHATSAPP_PREFILL_MESSAGE;
  const chatUrl = phoneDigits ? buildWhatsAppChatUrl(phoneDigits, prefillMessage) : null;

  return {
    isConfigured: Boolean(chatUrl),
    phoneDigits,
    prefillMessage,
    chatUrl,
  };
}
