# Eruditio source glyph coverage

This report compares the Unicode mappings in the four FontForge sources:

- `EruditioRegular.sfd`
- `EruditioItalic.sfd`
- `EruditioBold.sfd`
- `EruditioBoldItalic.sfd`

Only Unicode scalar values in the SFD `Encoding` records are counted. Unencoded glyphs and values outside the Unicode scalar range are excluded. The ranges below are maximal contiguous runs of code points mapped in **all four** sources; they are not Unicode-block boundaries.

## Coverage

| Source | Unicode-mapped code points |
|---|---:|
| Regular | 1,910 |
| Italic | 1,911 |
| Bold | 1,910 |
| Bold Italic | 1,911 |
| **Present in all four** | **1,910** |

Regular and Bold have identical Unicode mappings. Italic has one additional mapping absent from both: U+03A2, an unassigned Unicode code point. The four composite mappings U+00AD (soft hyphen), U+201B (single high-reversed-9 quotation mark), U+201F (double high-reversed-9 quotation mark), and U+2042 (asterism) are present in all three sources. Bold now uses the same reference construction as Regular: U+00AD references `hyphentwo`; U+201B is a 180° reference to `quoteleft`; U+201F uses two references to `quotereversed`; and U+2042 uses three references to `asterisk`.

## Unicode ranges present in all four

The 1,910 shared code points fall into these 171 contiguous ranges:

- `U+000D`, `U+0020–007E`, `U+00A0–0180`, `U+0186`, `U+0189`, `U+018E`, `U+0197`, `U+019A`, `U+019C`, `U+01A0–01A1`, `U+01AF–01B0`, `U+01B5–01B6`
- `U+01C0–01ED`, `U+01F0–01F5`, `U+01F8–021B`, `U+021E–021F`, `U+0226–0233`, `U+0237`, `U+023A–023D`, `U+0243–0249`, `U+024C–0276`, `U+0278–027B`, `U+027D–027E`, `U+0280–0284`
- `U+0287–0292`, `U+0294–0296`, `U+0298–0299`, `U+029B–029F`, `U+02A1–02A8`, `U+02B0`, `U+02B2–02B8`, `U+02BB–02BC`, `U+02BE–02C0`, `U+02C2–02C8`, `U+02CC`, `U+02D0–02D1`
- `U+02D8–02DE`, `U+02E0–02E9`, `U+0300–0320`, `U+0323–032A`, `U+032C–0345`, `U+0347–0348`, `U+034C`, `U+034F`, `U+0358–035A`, `U+035C`, `U+0361`, `U+0363–0377`
- `U+037A–037E`, `U+0384–038A`, `U+038C`, `U+038E–03A1`, `U+03A3–045F`, `U+0462–0463`, `U+0472–0477`, `U+0490–0491`, `U+04C1–04C2`, `U+04D0–04D3`, `U+04D6–04D7`, `U+04D9`
- `U+04DB–04DF`, `U+04E2–04E7`, `U+04EC–04F5`, `U+04F8–04F9`, `U+0591–05C7`, `U+05D0–05EA`, `U+05F0–05F4`, `U+1D35`, `U+1D43–1D45`, `U+1D47–1D4B`, `U+1D4D`, `U+1D4F–1D53`
- `U+1D56–1D58`, `U+1D5A–1D5B`, `U+1D5D–1D5F`, `U+1D62–1D67`, `U+1D9C`, `U+1DA0`, `U+1DBB`, `U+1DC4–1DC5`, `U+1DC8`, `U+1E00–1E99`, `U+1E9B–1E9E`, `U+1EA0–1EF9`
- `U+1F00–1F15`, `U+1F18–1F1D`, `U+1F20–1F45`, `U+1F48–1F4D`, `U+1F50–1F57`, `U+1F59`, `U+1F5B`, `U+1F5D`, `U+1F5F–1F7D`, `U+1F80–1FB4`, `U+1FB6–1FC0`, `U+1FC2–1FC4`
- `U+1FC6–1FD3`, `U+1FD6–1FDB`, `U+1FDD–1FEF`, `U+1FF2–1FF4`, `U+1FF6–1FFD`, `U+2000–2016`, `U+2018–2022`, `U+2024–2026`, `U+202A–2030`, `U+2032–203A`, `U+203C`, `U+203E–203F`
- `U+2042`, `U+2044`, `U+2047–2049`, `U+205F–2064`, `U+2066–2069`, `U+2070–2071`, `U+2074–208E`, `U+2090–2093`, `U+2095–209C`, `U+20A4`, `U+20A8`, `U+20AC`
- `U+20BD`, `U+2100–2101`, `U+2103`, `U+2105–2106`, `U+2109`, `U+2116`, `U+2120`, `U+2122`, `U+2126`, `U+2135–2138`, `U+2153–217F`, `U+2190–219B`
- `U+21A6`, `U+21A8`, `U+21AE`, `U+2200`, `U+2202`, `U+2206–2209`, `U+2211–2213`, `U+2215`, `U+221A`, `U+221D–221E`, `U+2260`, `U+2264–2265`
- `U+226E–2271`, `U+2282`, `U+2284`, `U+2295–2298`, `U+2460–2487`, `U+24B6–24EA`, `U+25CC`, `U+2619`, `U+2767`, `U+2C63`, `U+2C65`, `U+2C6F`
- `U+2C71`, `U+2E3A–2E3B`, `U+A71B–A71C`, `U+A793`, `U+F890–F89F`, `U+FB01–FB02`, `U+FB1D`, `U+FB1F`, `U+FB2A–FB36`, `U+FB38–FB3C`, `U+FB3E`, `U+FB40–FB41`
- `U+FB43–FB44`, `U+FB46–FB4F`, `U+FEFF`

## Mappings present in Italic or Bold but absent from Regular

| Code point | Character / description | SFD glyph name | Regular | Italic | Bold |
|---|---|---|:---:|:---:|:---:|
| `U+03A2` | Unassigned code point (mapped in Italic) | `uni03A2` | — | Yes | — |

No Bold-only additions were found. This is a character-map comparison; it does not assess whether outlines or metrics are stylistically complete or equivalent.

## Italic glyph construction status

Italic has every code point that Regular has. The last 150 were added by `glyphs/italic/match_regular.py`, whose help text (`-h`) says how each group is made: letters with bars, hooks and tails from the Italic letters; circled figures and letters from Regular's circle and the Italic figures and letters; phonetic letters and archaic Greek slanted from Regular; circled operators and the Hebrew letter symbols upright, as in Regular.

One unencoded Regular glyph has no Italic counterpart on purpose: `uni05E2.short`, the short ayin that makes room for marks below. Italic's ayin does not go below the baseline.

## Phonetic alphabet (IPA)

All four styles have the whole International Phonetic Alphabet: letters, clicks, ligatures, tone letters, arrows and accents. Regular's 72 additions were built by `glyphs/ipa/ipa_roman.py`, those of the other styles by `glyphs/ipa/ipa_styles.py`; both explain themselves with `-h`.

In the italics some letters look alike, because the italic a has one story: a and ɑ, ɐ and ɒ. Set phonetic text upright where the difference matters.

Bold Italic's small capitals, glottal stops, and Cyrillic and Greek capitals without a Latin twin are Bold's, narrowed and slanted, by `glyphs/bold/bold_italic_upright.py`.
