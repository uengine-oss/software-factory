// change 보드 앱 아이콘 — 이미지 라이브러리 없이 그려 PNG 로 쓴다(build.mjs 가 페이지 옆에 둔다).
// 파란 바탕에 흰 세 열(보드의 단계 열), 열마다 카드 수가 다르다.
//   any      투명 바탕 위 둥근 타일(안드로이드 런처 · 탭)
//   maskable 꽉 찬 타일, 그림은 가운데 60% 안(런처가 제 모양으로 자른다 — 안전 구역은 가운데 80%)
//   apple    꽉 찬 타일, 투명 없음(iOS 가 모서리를 깎는다)
import zlib from 'node:zlib'

const BLUE = [0x25, 0x7d, 0xe0]
const WHITE = [0xff, 0xff, 0xff]
const CRC = (() => {
  const t = new Uint32Array(256)
  for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0 }
  return t
})()
function crc32(buf) { let c = 0xffffffff; for (const b of buf) c = CRC[(c ^ b) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0 }
function chunk(type, data) {
  const len = Buffer.alloc(4); len.writeUInt32BE(data.length)
  const td = Buffer.concat([Buffer.from(type, 'ascii'), data])
  const crc = Buffer.alloc(4); crc.writeUInt32BE(crc32(td))
  return Buffer.concat([len, td, crc])
}
export function png(size, rgba) {
  const ihdr = Buffer.alloc(13)
  ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4)
  ihdr[8] = 8; ihdr[9] = 6
  const raw = Buffer.alloc((size * 4 + 1) * size)
  for (let y = 0; y < size; y++) Buffer.from(rgba.buffer, rgba.byteOffset + y * size * 4, size * 4).copy(raw, y * (size * 4 + 1) + 1)
  return Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), chunk('IHDR', ihdr),
    chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))])
}
function inRR(x, y, x0, y0, x1, y1, r) {
  if (x < x0 || x > x1 || y < y0 || y > y1) return false
  const cx = Math.min(Math.max(x, x0 + r), x1 - r), cy = Math.min(Math.max(y, y0 + r), y1 - r)
  return (x - cx) ** 2 + (y - cy) ** 2 <= r * r
}
export function icon(size, kind = 'any') {
  const full = kind !== 'any'
  const tile = full ? [0, 0, 1, 1, 0] : [0.04, 0.04, 0.96, 0.96, 0.2]
  const glyph = kind === 'maskable' ? 0.6 : 0.66
  const g0 = (1 - glyph) / 2
  const cw = glyph * 0.27, gap = (glyph - 3 * cw) / 2
  const ch = glyph * 0.2, cg = glyph * 0.06 // 카드 높이 · 간격
  const counts = [3, 2, 1]
  const cards = []
  counts.forEach((n, i) => { for (let k = 0; k < n; k++) { const x0 = g0 + i * (cw + gap), y0 = g0 + glyph * 0.12 + k * (ch + cg); cards.push([x0, y0, x0 + cw, y0 + ch, cw * 0.18]) } })
  const heads = [0, 1, 2].map((i) => { const x0 = g0 + i * (cw + gap); return [x0, g0, x0 + cw, g0 + glyph * 0.05, glyph * 0.025] })
  const shapes = cards.concat(heads)
  const px = new Uint8Array(size * size * 4)
  const S = 4
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let a = 0, w = 0
      for (let sy = 0; sy < S; sy++) {
        for (let sx = 0; sx < S; sx++) {
          const u = (x + (sx + 0.5) / S) / size, v = (y + (sy + 0.5) / S) / size
          if (!inRR(u, v, tile[0], tile[1], tile[2], tile[3], tile[4])) continue
          a++
          if (shapes.some((b) => inRR(u, v, b[0], b[1], b[2], b[3], b[4]))) w++
        }
      }
      const i = (y * size + x) * 4
      if (!a) continue
      const t = w / a
      for (let c = 0; c < 3; c++) px[i + c] = Math.round(BLUE[c] * (1 - t) + WHITE[c] * t)
      px[i + 3] = full ? 255 : Math.round((a / (S * S)) * 255)
    }
  }
  return png(size, px)
}
export function iconSet() {
  return [['icon-192.png', icon(192, 'any')], ['icon-512.png', icon(512, 'any')],
    ['icon-maskable-512.png', icon(512, 'maskable')], ['apple-touch-icon.png', icon(180, 'apple')]]
}
