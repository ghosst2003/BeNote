import { test } from 'node:test'
import assert from 'node:assert/strict'
import { phoneLink, whatsappLink, telegramLink } from '../src/contactLinks.js'

test('phone links preserve explicit country prefixes and reject unexpected input', () => {
  assert.equal(phoneLink('+44 (7700) 900-000'), 'tel:+447700900000')
  assert.equal(phoneLink('020 7000 0000'), 'tel:02070000000')
  for (const value of ['+44 (0) 7700 900000', '123;ext=5', '12+345', 'javascript:123', '1\n234']) assert.equal(phoneLink(value), null)
})

test('WhatsApp links require unambiguous international numbers', () => {
  assert.equal(whatsappLink('+357 12345678'), 'https://wa.me/35712345678')
  assert.equal(whatsappLink('0044 (7700) 900-000'), 'https://wa.me/447700900000')
  assert.equal(whatsappLink('00123456789012345'), 'https://wa.me/123456789012345')
  for (const value of ['7700900000', '+44 (0) 7700 900000', 'https://evil.test', '+44/../123456', '+0 1234567', '+44123?x=5']) assert.equal(whatsappLink(value), null)
})

test('Telegram links support usernames or international numbers without arbitrary URLs', () => {
  assert.equal(telegramLink('@alice_123'), 'https://t.me/alice_123')
  assert.equal(telegramLink('alice_123'), 'https://t.me/alice_123')
  assert.equal(telegramLink('+357 12345678'), 'https://t.me/+35712345678')
  assert.equal(telegramLink('00357 12345678'), 'https://t.me/+35712345678')
  for (const value of ['12345678', '@a/b', '@alice?start=foo', 'https://evil.test', '@share', '+44 (0) 7700 900000']) assert.equal(telegramLink(value), null)
})
