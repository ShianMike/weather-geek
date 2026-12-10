# WMO WIS2 end-to-end discovery, BUFR decoding, and cache deduplication

## 1. Global Discovery Catalogue (GDC) -> Global Broker -> Global Cache -> BUFR4

1. **Discover dataset metadata & topic**: Query a WIS2 Global Discovery Catalogue (`https://wis2-gdc.weather.gc.ca/collections/wis2-discovery-metadata`) to confirm the topic hierarchy (`cache/a/wis2/<centre-id>/data/core/...` for cached public products or `origin/a/wis2/...`), license, and geometry.
2. **Subscribe to a public Global Broker**: Connect anonymously (username `everyone`, password `everyone`) to a public WIS2 broker over MQTT-over-WebSockets (`wss://globalbroker.meteo.fr:443/mqtt`) or TLS MQTT (`wis2.dwd.de:8883`), subscribing to the target topic filter (for example `cache/a/wis2/+/data/core/weather/surface-based-observations/synop/#`).
3. **Deduplicate mirrored notifications**: Multiple Global Caches (`gc.wis.cma.cn`, `wis2data.kma.go.kr`, broker relays) republish the same observation with different cache URLs. Always deduplicate incoming notification GeoJSON messages by:
   - `properties.data_id` (unique observation identity across centres and caches), and
   - `properties.integrity` (`{"method": "sha512", "value": "<base64>"}`), fetching the canonical/update `.bufr4` payload only once per `(data_id, integrity.value)` pair.
4. **Fetch and decode with `eccodes`**: Check binary magic (`b"BUFR"`), verify SHA-512 / SHA-256 against notification metadata if needed, unpack (`eccodes.codes_set(bid, "unpack", 1)`), and explicitly convert `CODES_MISSING_DOUBLE` (`-1e+100`) / missing code sentinels to `NaN`.

## 2. Verified Dec 9, 2026 live replay

- **Broker & topic**: Connected to `globalbroker.meteo.fr:443` (`/mqtt` WebSockets, anonymous `everyone`/`everyone`), capturing 6 SYNOP notifications (`14:47:12 UTC`).
- **Cache deduplication evidence**: `properties.data_id = kg-kyrgyzhydromet:core.surface-based-observations.synop/WIGOS_0-417-0-38461_20261209T144000` arrived simultaneously from:
  - CMA Global Cache (`https://gc.wis.cma.cn/20261209/cache/a/wis2/kg-kyrgyzhydromet/data/core/weather/surface-based-observations/synop/WIGOS_0-417-0-38461_20261209T144000.bufr4`), and
  - KMA Global Cache (`https://wis2data.kma.go.kr/data/2026-12-09/cache/a/wis2/kg-kyrgyzhydromet/data/core/weather/surface-based-observations/synop/WIGOS_0-417-0-38461_20261209T144000.bufr4`),
  both sharing identical `properties.integrity` (`sha512 = 8h9XzLt3/m6zECTAn8PsBK9bPsiOSbGBqHlY6luFCFQx1/RudNDEvEaOenZhqz00CzJ5STQUCuc/Oj5SP5dyag==`).
- **Decoded BUFR4 check**: Downloaded `WIGOS_0-417-0-38461_20261209T144000.bufr4` (`384 B`, SHA-256 `722ab12bb6fb936e...`), decoded with `eccodes`:
  - `wigosIssuerOfIdentifier = 417`, `wigosLocalIdentifierCharacter = '38461'` -> WIGOS ID **`0-417-0-38461`** (`blockNumber=38, stationNumber=461`, Kyrgyzstan),
  - UTC timestamp **`2026-12-09 14:40:00Z`**, coordinates **`41.69577°N, 70.63989°E`**,
  - Surface meteorological variables carried BUFR missing sentinel **`-1e+100`** (`CODES_MISSING_DOUBLE`, masked rather than plotted as numeric).
