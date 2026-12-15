import base64
import html
import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

# ==============================================================================
# しぇあぷる - Japan Spirit - 「旅に出るっ！」専用ページ (shareple_travel_page.py)
# ==============================================================================

try:
    st.set_page_config(
        page_title="旅に出るっ！ | しぇあぷる - Japan Spirit -",
        page_icon="🍎",
        layout="wide",
    )
except Exception:
    pass

OSM_USER_AGENT = "SharepleJapanSpiritTravel/0.2 (local prototype)"
SETTINGS_PATH = Path(__file__).with_name("user_settings.json")


# ------------------------------------------------------------------------------
# 1. 設定読み書き（出発地の共有・保持）
# ------------------------------------------------------------------------------
def load_user_settings() -> dict:
    try:
        if SETTINGS_PATH.exists():
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_user_settings(data: dict) -> None:
    temp_path = SETTINGS_PATH.with_suffix(".json.tmp")
    temp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(SETTINGS_PATH)


@st.cache_data(show_spinner=False)
def _build_ojiringo_circle_uri(img_path_str: str) -> str:
    import io
    from PIL import Image, ImageDraw
    with Image.open(img_path_str) as im:
        im = im.convert("RGBA")
        w, h = im.size
        side = min(w, h)
        left = (w - side) // 2
        top = (h - side) // 2
        im = im.crop((left, top, left + side, top + side))
        scale = 4
        mask_hi = Image.new("L", (side * scale, side * scale), 0)
        draw = ImageDraw.Draw(mask_hi)
        draw.ellipse((0, 0, side * scale - 1, side * scale - 1), fill=255)
        mask = mask_hi.resize((side, side), Image.Resampling.LANCZOS)
        out = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        out.paste(im, (0, 0), mask)
        buf = io.BytesIO()
        out.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"

def get_ojiringo_circle_data_uri() -> str:
    base_dir = Path(__file__).resolve().parent
    cache_candidates = [
        base_dir / "uploads" / ".ojiringo_circle_cache.png",
        base_dir / "uploads" / ".ojiringo_circle_cache.jpg",
        base_dir / ".ojiringo_circle_cache.png",
        base_dir / ".ojiringo_circle_cache.jpg",
    ]
    for p in cache_candidates:
        if p.is_file():
            try:
                mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
                b64 = base64.b64encode(p.read_bytes()).decode("ascii")
                return f"data:{mime};base64,{b64}"
            except Exception:
                pass
    raw_candidates = [
        base_dir / "ojiringo.jpg",
        base_dir / "ojiringo.png",
        base_dir / "requirements.jpg",
        base_dir.parent / "ojiringo.jpg",
        base_dir.parent / "requirements.jpg",
    ]
    for p in raw_candidates:
        if p.is_file():
            try:
                return _build_ojiringo_circle_uri(str(p))
            except Exception:
                pass
    return ""

TRIP_THEME_PRESETS = {
    "🚗 日帰りドライブ・お出かけ": {
        "en_label": "🚗 Day Drive & Road Trip",
        "default_mode": "自家用車（普通車）",
        "spot_hints": "道の駅・ご当地グルメ・日帰り温泉・お土産処",
        "spot_hints_en": "Michi-no-Eki roadside stations, local food, day onsen & souvenirs",
        "need_rental": False,
        "need_hotel": False,
        "ojiringo_tip": "日帰りドライブは「行きに道の駅・帰りに日帰り温泉やご当地グルメ」を挟むと満足度がグッと上がるぞ！まずは出発地と目的地を入れてみよう。",
        "ojiringo_tip_en": "For a day drive, stop by a roadside Michi-no-Eki on the way and relax at a day onsen with local food on the way back!",
    },
    "🏨 1泊〜の旅行・ドライブ（宿泊・レンタカー）": {
        "en_label": "🏨 Overnight Trip (Stay & Rental Car)",
        "default_mode": "レンタカー",
        "spot_hints": "観光スポット・ご当地グルメ・宿泊施設・お土産処",
        "spot_hints_en": "Sightseeing spots, local restaurants, hotels/ryokan & souvenir shops",
        "need_rental": True,
        "need_hotel": True,
        "ojiringo_tip": "お泊まり旅は、移動コストだけじゃなく宿やレンタカーの空き状況も早めに見ておくと安心だ！割り勘人数も入れてみんなで比べよう。",
        "ojiringo_tip_en": "For overnight trips, check hotel/ryokan and rental car availability early alongside split travel costs!",
    },
    "⛺ キャンプ・アウトドア": {
        "en_label": "⛺ Camping & Outdoor",
        "default_mode": "自家用車（普通車）",
        "spot_hints": "地元スーパー/直売所・道の駅・薪販売所・日帰り温泉",
        "spot_hints_en": "Local supermarkets, farmers markets, firewood stands & day onsen",
        "need_rental": False,
        "need_hotel": False,
        "ojiringo_tip": "キャンプ前は現地近くのスーパー・直売所や立ち寄り湯のチェックがカギ！薪や食材の買い出しメモもリストに入れておこう。",
        "ojiringo_tip_en": "Before setting up camp, locate nearby supermarkets for fresh food and a nearby day onsen for a warm soak!",
    },
    "🎣 釣り遠征": {
        "en_label": "🎣 Fishing Expedition",
        "default_mode": "自家用車（普通車）",
        "spot_hints": "釣具店・朝飯食堂・港近くの道の駅・日帰り温泉",
        "spot_hints_en": "Tackle shops, early-morning diners, harbor roadside stations & day onsen",
        "need_rental": False,
        "need_hotel": True,
        "ojiringo_tip": "釣り遠征は早朝の動きが命！釣具店や朝ごはん処・帰りの温泉を押さえておくと、釣果も疲れの抜け方も違うぞ。",
        "ojiringo_tip_en": "Early morning timing is everything! Pin local tackle shops, breakfast spots and a hot spring on the return route.",
    },
    "🏍️ ツーリング": {
        "en_label": "🏍️ Motorcycle Touring",
        "default_mode": "バイク・ツーリング",
        "spot_hints": "道の駅・峠の茶屋・ご当地グルメ・日帰り温泉",
        "spot_hints_en": "Michi-no-Eki rest stops, mountain passes, local comfort food & day onsen",
        "need_rental": False,
        "need_hotel": False,
        "ojiringo_tip": "ツーリングは休憩ポイントの道の駅と、冷えた体を温める立ち寄り湯が相性抜群！無理のない片道距離・時間で組もう。",
        "ojiringo_tip_en": "Pair scenic Michi-no-Eki rest stops with a warm day onsen to recharge during your ride!",
    },
}

TRANSPORT_PRESETS = {
    "自家用車（普通車）": {
        "en_label": "Private Car (Standard)",
        "fuel_efficiency": 15.0,
        "gas_price": 175,
        "highway_default": 0,
        "rental_default": 0,
        "use_highway": True,
        "is_rental": False,
        "maps_mode": "driving",
    },
    "自家用車（軽自動車）": {
        "en_label": "Private Car (Kei Compact)",
        "fuel_efficiency": 18.0,
        "gas_price": 175,
        "highway_default": 0,
        "rental_default": 0,
        "use_highway": True,
        "is_rental": False,
        "maps_mode": "driving",
    },
    "レンタカー": {
        "en_label": "Rental Car",
        "fuel_efficiency": 15.0,
        "gas_price": 175,
        "highway_default": 0,
        "rental_default": 6800,
        "use_highway": True,
        "is_rental": True,
        "maps_mode": "driving",
    },
    "電車・バス（公共交通）": {
        "en_label": "Train & Bus (Public Transit)",
        "fuel_efficiency": 1.0,
        "gas_price": 0,
        "highway_default": 0,
        "rental_default": 0,
        "use_highway": False,
        "is_rental": False,
        "maps_mode": "transit",
    },
    "バイク・ツーリング": {
        "en_label": "Motorcycle / Touring",
        "fuel_efficiency": 25.0,
        "gas_price": 175,
        "highway_default": 0,
        "rental_default": 0,
        "use_highway": True,
        "is_rental": False,
        "maps_mode": "driving",
    },
}


# ------------------------------------------------------------------------------
# 2B. 収益化（アフィリエイト）リンク設定ブロック
# ※ affiliate_config.json がある場合はそちらの設定も自動反映します
# ------------------------------------------------------------------------------
def _load_external_aff_config() -> dict:
    cfg_path = Path(__file__).resolve().parent / "affiliate_config.json"
    if cfg_path.is_file():
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}


_EXT_AFF = _load_external_aff_config()
_STAY_URLS = _EXT_AFF.get("STAY_AFF_URLS") if isinstance(_EXT_AFF.get("STAY_AFF_URLS"), dict) else {}

AFFILIATE_CONFIG = {
    "hotel_custom_url": str(_STAY_URLS.get("rakuten_travel") or _STAY_URLS.get("default") or ""),
    "car_custom_url": str(_EXT_AFF.get("RENTAL_CAR_AFF_PREFIX") or ""),
    "work_custom_url": "",
    "default_hotel_query": "温泉 ドライブ",
    "default_car_url": "https://cars.travel.rakuten.co.jp/cars/",
    "default_work_query": "ビジネスホテル 駅近 出張",
    "show_work_link_by_default": False,
}


_DEFAULT_AFFILIATE_CONFIG = {
    "AMAZON_TAG": "sharepile-22",
    "RAKUTEN_AFF_ID": "59ff96fb.5aa069e0.59ff96fc.6c8ae826",
    "YAHOO_AFF_PREFIX": "https://af.moshimo.com/af/c/click?a_id=5964203&p_id=1225&pc_id=1925&pl_id=18502&url=",
    "YAHOO_CLIENT_ID": "dmVyPTIwMjUwNyZpZD1YMkhnRmttSHBEJmhhc2g9TVRjMU0ySmpNMlU0WmpZeE1EYzVaQQ",
    "EBAY_CAMPID": "5339265157",
    "BUYEE_AFF_PREFIX": "",
    "RENTAL_CAR_AFF_PREFIX": "https://af.moshimo.com/af/c/click?a_id=5964209&p_id=55&pc_id=55&pl_id=624&url=",
    "SKI_ACTIVITY_AFF_URL": "https://af.moshimo.com/af/c/click?a_id=5964209&p_id=55&pc_id=55&pl_id=624&url=https%3A%2F%2Ftravel.rakuten.co.jp%2Fspecial%2Fski%2F",
    "PROXY_REQUEST_URL": "",
    "STAY_AFF_URLS": {
        "default": "https://af.moshimo.com/af/c/click?a_id=5964209&p_id=55&pc_id=55&pl_id=624&url=https%3A%2F%2Ftravel.rakuten.co.jp%2F",
        "rakuten_travel": "https://af.moshimo.com/af/c/click?a_id=5964209&p_id=55&pc_id=55&pl_id=624&url=https%3A%2F%2Ftravel.rakuten.co.jp%2F",
        "rakuten_gora": "https://af.moshimo.com/af/c/click?a_id=5964210&p_id=57&pc_id=57&pl_id=646&url=https%3A%2F%2Fgora.golf.rakuten.co.jp%2F",
        "rakuten_gora_prefix": "https://af.moshimo.com/af/c/click?a_id=5964210&p_id=57&pc_id=57&pl_id=646&url=",
        "world_air_system": "https://af.moshimo.com/af/c/click?a_id=5964231&p_id=1373&pc_id=2333&pl_id=20590&url=https%3A%2F%2Fwww.was-jp.com%2F",
        "world_air_system_prefix": "https://af.moshimo.com/af/c/click?a_id=5964231&p_id=1373&pc_id=2333&pl_id=20590&url=",
        "ena": "https://af.moshimo.com/af/c/click?a_id=5964236&p_id=2318&pc_id=4982&pl_id=30548&url=https%3A%2F%2Fwww.ena.travel%2F%3Fmediacd%3Dmcd-moshimo",
        "ena_prefix": "https://af.moshimo.com/af/c/click?a_id=5964236&p_id=2318&pc_id=4982&pl_id=30548&url=",
        "moshimo_5964217": "https://af.moshimo.com/af/c/click?a_id=5964217&p_id=5701&pc_id=15749&pl_id=74036",
        "moshimo_5964243": "https://af.moshimo.com/af/c/click?a_id=5964243&p_id=1847&pc_id=3583&pl_id=26133",
        "moshimo_5964249": "https://af.moshimo.com/af/c/click?a_id=5964249&p_id=3201&pc_id=7496&pl_id=64681",
        "yamauchi_sengyo": "https://af.moshimo.com/af/c/click?a_id=5964253&p_id=1397&pc_id=2398&pl_id=20852&url=https%3A%2F%2Fwww.yamauchi-f.com%2F",
        "yamauchi_sengyo_prefix": "https://af.moshimo.com/af/c/click?a_id=5964253&p_id=1397&pc_id=2398&pl_id=20852&url=",
        "gala_yuzawa": "",
        "hakuba_happo": "",
        "zao_onsen": "",
        "niseko_hirafu": "",
    },
}


def load_affiliate_config() -> dict:
    cfg = dict(_DEFAULT_AFFILIATE_CONFIG)
    cfg["STAY_AFF_URLS"] = dict(_DEFAULT_AFFILIATE_CONFIG["STAY_AFF_URLS"])
    cfg_path = Path(__file__).resolve().parent / "affiliate_config.json"
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                for k, v in loaded.items():
                    if k == "STAY_AFF_URLS" and isinstance(v, dict):
                        cfg["STAY_AFF_URLS"].update(v)
                    else:
                        cfg[k] = v
        except Exception:
            pass
    return cfg

_AFF_CFG = load_affiliate_config()

AMAZON_TAG = str(_AFF_CFG.get("AMAZON_TAG", "") or "")

RAKUTEN_AFF_ID = str(_AFF_CFG.get("RAKUTEN_AFF_ID", "") or "")

YAHOO_AFF_PREFIX = str(_AFF_CFG.get("YAHOO_AFF_PREFIX", "") or "")

YAHOO_CLIENT_ID = str(_AFF_CFG.get("YAHOO_CLIENT_ID", "") or "")

BUYEE_AFF_PREFIX = str(_AFF_CFG.get("BUYEE_AFF_PREFIX", "") or "")

EBAY_CAMPID = str(_AFF_CFG.get("EBAY_CAMPID", "") or "")

RENTAL_CAR_AFF_PREFIX = str(_AFF_CFG.get("RENTAL_CAR_AFF_PREFIX", "") or "")

SKI_ACTIVITY_AFF_URL = str(_AFF_CFG.get("SKI_ACTIVITY_AFF_URL", "") or "")

PROXY_REQUEST_URL = str(_AFF_CFG.get("PROXY_REQUEST_URL", "") or "")

STAY_AFF_URLS = dict(_AFF_CFG.get("STAY_AFF_URLS") or {})

RAKUTEN_TRAVEL_AFF_URL = (
    str(STAY_AFF_URLS.get("rakuten_travel") or STAY_AFF_URLS.get("default") or "https://travel.rakuten.co.jp/").strip()
)

WINTER_ONSEN_TRAVEL_URL = RAKUTEN_TRAVEL_AFF_URL

def is_valid_url(url_text):
    if not url_text:
        return False
    cleaned = url_text.strip()
    return cleaned.startswith("http://") or cleaned.startswith("https://")

def wrap_rakuten_affiliate(raw_rakuten_url):
    if RAKUTEN_AFF_ID.strip():
        aff_id = urllib.parse.quote(RAKUTEN_AFF_ID.strip())
        pc_encoded = urllib.parse.quote(raw_rakuten_url, safe="")
        return f"https://hb.afl.rakuten.co.jp/hgc/{aff_id}/?pc={pc_encoded}&m={pc_encoded}"
    return raw_rakuten_url

def build_yahoo_shopping_search_url(query_text, page_size=20):
    q = (query_text or "").strip()
    raw_yahoo_url = f"https://shopping.yahoo.co.jp/search?p={urllib.parse.quote(q)}"
    if YAHOO_AFF_PREFIX.strip():
        prefix = YAHOO_AFF_PREFIX.strip()
        if "url=" in prefix or prefix.endswith("="):
            return f"{prefix}{urllib.parse.quote(raw_yahoo_url, safe='')}"
        return f"{prefix}{urllib.parse.quote(q)}"
    if YAHOO_CLIENT_ID.strip():
        params = {
            "appid": YAHOO_CLIENT_ID.strip(),
            "query": q,
            "results": str(page_size),
        }
        return f"https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch?{urllib.parse.urlencode(params)}"
    return raw_yahoo_url

def build_hotel_search_url(query_text, resort_info=None, mode_label="🇯🇵 国内マニア向け (Japanese)"):
    if resort_info:
        r_id = resort_info.get("id", "")
        aff_override = STAY_AFF_URLS.get(r_id, "").strip()
        if is_valid_url(aff_override):
            return aff_override

    if resort_info and mode_label in ["🇺🇸 Overseas Fans (English)", "🌍 SCRAMBLE MODE (国内×海外 融合)"]:
        en_q = resort_info.get("stay_area_en") or resort_info.get("resort_en") or "Japan ski hotel onsen"
        return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(en_q)}"

    target_q = (query_text or "").strip()
    if resort_info and not target_q:
        target_q = resort_info.get("stay_query") or resort_info.get("resort_jp") or "温泉 宿泊"

    if target_q:
        return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(target_q)}"
    return RAKUTEN_TRAVEL_AFF_URL

def build_rental_car_url(station_or_area_text):
    q = f"{station_or_area_text.strip()} レンタカー" if station_or_area_text and station_or_area_text.strip() else "レンタカー"
    encoded = urllib.parse.quote(q)
    raw_url = f"https://www.google.com/maps/search/?api=1&query={encoded}"
    if RENTAL_CAR_AFF_PREFIX.strip():
        prefix = RENTAL_CAR_AFF_PREFIX.strip()
        if "url=" in prefix or prefix.endswith("="):
            return f"{prefix}{urllib.parse.quote(raw_url, safe='')}"
        return f"{prefix}{encoded}"
    return raw_url

def build_rental_car_booking_url(station_or_area_text=None):
    raw_booking_url = "https://cars.travel.rakuten.co.jp/cars/"
    if RENTAL_CAR_AFF_PREFIX.strip():
        prefix = RENTAL_CAR_AFF_PREFIX.strip()
        if "url=" in prefix or prefix.endswith("="):
            return f"{prefix}{urllib.parse.quote(raw_booking_url, safe='')}"
        return prefix
    return raw_booking_url


def build_ski_activity_url(resort_query_text):
    if is_valid_url(SKI_ACTIVITY_AFF_URL):
        return SKI_ACTIVITY_AFF_URL.strip()
    encoded = urllib.parse.quote((resort_query_text or "Japan ski resort lift pass rental").strip())
    return f"https://www.klook.com/en-US/search/result/?query={encoded}"


def build_affiliate_links(destination: str, theme_label: str, is_rental_mode: bool, is_en: bool = False) -> list[dict]:
    dest_clean = destination.strip()
    links = []

    if is_en:
        q_stay = f"{dest_clean} hotel ryokan onsen".strip() if dest_clean else "Japan hotel ryokan onsen"
        hotel_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(q_stay)}"
        links.append({
            "label": "🏨 Find Hotels & Onsen Ryokan (PR)",
            "url": hotel_url,
            "role": "hotel",
        })
        q_car = f"{dest_clean} car rental".strip() if dest_clean else "Japan station car rental"
        car_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(q_car)}"
        links.append({
            "label": "🚗 Compare Rental Cars Near Destination (PR)",
            "url": car_url,
            "role": "car",
        })
        return links

    if AFFILIATE_CONFIG["hotel_custom_url"].strip():
        hotel_url = AFFILIATE_CONFIG["hotel_custom_url"].strip()
    else:
        query_str = f"{dest_clean} {theme_label}".strip() if dest_clean else AFFILIATE_CONFIG["default_hotel_query"]
        hotel_url = f"https://travel.rakuten.co.jp/keyword/search.html?f_query={urllib.parse.quote(query_str)}"

    links.append({
        "label": "🏨 目的地周辺の宿・日帰りプランを探す（楽天トラベル）",
        "url": hotel_url,
        "role": "hotel",
    })

    if AFFILIATE_CONFIG["car_custom_url"].strip():
        raw_car = AFFILIATE_CONFIG["default_car_url"]
        prefix = AFFILIATE_CONFIG["car_custom_url"].strip()
        if "url=" in prefix or prefix.endswith("="):
            car_url = f"{prefix}{urllib.parse.quote(raw_car, safe='')}"
        else:
            car_url = prefix
    else:
        car_url = AFFILIATE_CONFIG["default_car_url"]

    car_label = (
        "🚗 選択中のレンタカーを比較・予約する（楽天トラベル）"
        if is_rental_mode
        else "🚗 行楽・遠征用のレンタカーを比較する（楽天トラベル）"
    )
    links.append({
        "label": car_label,
        "url": car_url,
        "role": "car",
    })

    show_work = bool(AFFILIATE_CONFIG["show_work_link_by_default"]) or ("出張" in theme_label) or ("ビジネス" in theme_label)
    if show_work:
        if AFFILIATE_CONFIG["work_custom_url"].strip():
            work_url = AFFILIATE_CONFIG["work_custom_url"].strip()
        else:
            work_q = f"{dest_clean} {AFFILIATE_CONFIG['default_work_query']}".strip()
            work_url = f"https://travel.rakuten.co.jp/keyword/search.html?f_query={urllib.parse.quote(work_q)}"
        links.append({
            "label": "💼 出張・お仕事先の宿を探す（楽天トラベル）",
            "url": work_url,
            "role": "work",
        })

    return links


# ------------------------------------------------------------------------------
# 3. コピペテキスト・URL自動抽出ロジック（手打ち削減用パーサー）
# ------------------------------------------------------------------------------
def parse_shared_route_text(raw_text: str) -> dict:
    result = {
        "distance_km": None,
        "duration_min": None,
        "fare_yen": None,
        "urls": [],
        "spot_lines": [],
    }
    if not raw_text or not raw_text.strip():
        return result

    text = raw_text.strip()
    result["urls"] = re.findall(r'https?://[^\s<>"]+', text)

    dist_match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:km|キロ)", text, re.IGNORECASE)
    if dist_match:
        result["distance_km"] = float(dist_match.group(1))

    hour_min = re.search(r"([0-9]+)\s*時間\s*([0-9]+)\s*分", text)
    if hour_min:
        result["duration_min"] = int(hour_min.group(1)) * 60 + int(hour_min.group(2))
    else:
        only_hour = re.search(r"([0-9]+)\s*時間", text)
        only_min = re.search(r"([0-9]+)\s*分", text)
        if only_hour:
            result["duration_min"] = int(only_hour.group(1)) * 60
        elif only_min:
            result["duration_min"] = int(only_min.group(1))

    yen_matches = re.findall(r"(?:[￥¥]\s*([0-9][0-9,]*)|([0-9][0-9,]*)\s*円)", text)
    parsed_yens = []
    for m1, m2 in yen_matches:
        val_str = (m1 or m2).replace(",", "")
        if val_str.isdigit():
            parsed_yens.append(int(val_str))
    if parsed_yens:
        result["fare_yen"] = max(parsed_yens)

    for line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", line).strip(" ・-・\t")
        if not cleaned or cleaned.startswith("http"):
            continue
        if len(cleaned) < 2 or len(cleaned) > 45:
            continue
        if re.fullmatch(r"[0-9,.\s円分時間kmKM￥¥/]+", cleaned):
            continue
        result["spot_lines"].append(cleaned)

    return result


# ------------------------------------------------------------------------------
# 4. OpenStreetMap 周辺拠点・立ち寄り候補検索
# ------------------------------------------------------------------------------
@st.cache_data(ttl=86400, show_spinner=False)
def reverse_geocode_coords(lat: float, lon: float):
    params = urllib.parse.urlencode({
        "lat": f"{lat:.6f}",
        "lon": f"{lon:.6f}",
        "format": "jsonv2",
        "accept-language": "ja",
    })
    request = urllib.request.Request(
        "https://nominatim.openstreetmap.org/reverse?" + params,
        headers={"User-Agent": OSM_USER_AGENT, "Accept-Language": "ja"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        data = json.loads(response.read().decode("utf-8"))
    addr = data.get("address", {})
    pref = addr.get("province") or addr.get("state") or ""
    city = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("county") or ""
    suburb = addr.get("suburb") or addr.get("neighbourhood") or addr.get("quarter") or addr.get("road") or ""
    short_label = "".join([pref, city, suburb]).strip()
    return {
        "short_label": short_label or data.get("display_name", f"{lat:.5f}, {lon:.5f}"),
        "display_name": data.get("display_name", ""),
        "lat": lat,
        "lon": lon,
    }


@st.cache_data(ttl=86400, show_spinner=False)
def geocode_destination(address: str):
    params = urllib.parse.urlencode({
        "q": address,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "jp",
    })
    request = urllib.request.Request(
        "https://nominatim.openstreetmap.org/search?" + params,
        headers={"User-Agent": OSM_USER_AGENT, "Accept-Language": "ja"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        data = json.loads(response.read().decode("utf-8"))
    if not data:
        return None
    return {
        "lat": float(data[0]["lat"]),
        "lon": float(data[0]["lon"]),
        "display_name": data[0].get("display_name", address),
    }


@st.cache_data(ttl=86400, show_spinner=False)
def find_nearby_hubs_and_spots(lat: float, lon: float):
    query = f"""[out:json][timeout:25];
(
  node(around:5000,{lat},{lon})[highway=motorway_junction];
  way(around:5000,{lat},{lon})[highway=motorway_junction];
  node(around:5000,{lat},{lon})[railway~"^(station|halt)$"];
  node(around:5000,{lat},{lon})[amenity=services];
  way(around:5000,{lat},{lon})[amenity=services];
  node(around:5000,{lat},{lon})[amenity=public_bath];
  way(around:5000,{lat},{lon})[amenity=public_bath];
  node(around:5000,{lat},{lon})[leisure=spa];
  way(around:5000,{lat},{lon})[leisure=spa];
);
out center tags;"""
    request = urllib.request.Request(
        "https://overpass-api.de/api/interpreter",
        data=urllib.parse.urlencode({"data": query}).encode("utf-8"),
        headers={
            "User-Agent": OSM_USER_AGENT,
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(request, timeout=40) as response:
        data = json.loads(response.read().decode("utf-8"))

    def distance_km(a: float, b: float, c: float, d: float) -> float:
        radius = 6371.0
        p1, p2 = math.radians(a), math.radians(c)
        dp = math.radians(c - a)
        dl = math.radians(d - b)
        h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return 2 * radius * math.asin(math.sqrt(h))

    places = []
    for element in data.get("elements", []):
        tags = element.get("tags", {})
        center = element.get("center", {})
        place_lat = element.get("lat", center.get("lat"))
        place_lon = element.get("lon", center.get("lon"))
        if place_lat is None or place_lon is None:
            continue

        raw_name = tags.get("name") or tags.get("ref") or ""
        if tags.get("highway") == "motorway_junction":
            category = "高速道路IC"
            name = raw_name or "名称未登録のIC"
        elif tags.get("amenity") == "services" or "道の駅" in raw_name:
            category = "道の駅・SA/PA"
            name = raw_name or "道の駅・休憩施設"
        elif tags.get("amenity") == "public_bath" or tags.get("leisure") == "spa" or "温泉" in raw_name:
            category = "日帰り温泉・入浴"
            name = raw_name or "入浴施設"
        else:
            category = "駅"
            name = raw_name or "名称未登録の駅"

        dist = distance_km(lat, lon, float(place_lat), float(place_lon))
        places.append({
            "種類": category,
            "名称": name,
            "直線距離": round(dist, 2),
            "緯度": float(place_lat),
            "経度": float(place_lon),
        })

    places.sort(key=lambda x: x["直線距離"])
    unique = []
    seen = set()
    for item in places:
        key = (item["種類"], item["名称"], round(item["緯度"], 4), round(item["経度"], 4))
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique[:30]


# ------------------------------------------------------------------------------
# 5. モバイル対応CSS＆おじリンゴミニ案内スタイル
# ------------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .stApp,
    [data-testid="stAppViewContainer"],
    [data-testid="stAppViewContainer"] > .main,
    section.main,
    .main .block-container {
        background-color: transparent !important;
    }
    .stApp,
    [data-testid="stAppViewContainer"] {
        background: linear-gradient(180deg, #ffe9e0 0%, #fff3ec 45%, #ffe6db 100%) !important;
        font-family: 'Yu Gothic UI', 'Meiryo', 'Segoe UI', sans-serif;
    }
    [data-testid="stHeader"],
    header[data-testid="stHeader"] {
        background: rgba(255, 233, 224, 0.92) !important;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #fff5f0 0%, #ffe8de 100%) !important;
        border-right: 1px solid #f4c7b4;
    }
    .block-container { padding-top: 3.8rem; padding-bottom: 3rem; }
    .ojiringo-banner {
        display: flex;
        align-items: center;
        gap: 14px;
        border: 2px solid #e06d53;
        background: linear-gradient(135deg, #fff8f5 0%, #fff1eb 100%);
        border-radius: 14px;
        padding: 14px 18px;
        margin-bottom: 1rem;
    }
    .ojiringo-avatar {
        flex: 0 0 auto;
        width: 64px;
        height: 64px;
        border-radius: 50%;
        overflow: hidden;
        background: #d9edf2;
        border: 2px solid #e06d53;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 2px 6px rgba(184, 59, 36, 0.14);
    }
    .ojiringo-avatar img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        border-radius: 50%;
        display: block;
    }
    .ojiringo-mini-guide {
        background: #ffffff;
        border: 1.5px solid #f09a82;
        border-left: 5px solid #c2410c;
        border-radius: 12px;
        padding: 12px 15px;
        margin-bottom: 1rem;
        box-shadow: 0 4px 12px rgba(194, 65, 12, 0.06);
    }
    .ojiringo-mini-badge {
        display: inline-block;
        background: #fff1eb;
        color: #9a3412;
        border: 1px solid #fdba74;
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 0.78rem;
        font-weight: 800;
        margin-bottom: 6px;
    }
    .travel-brand-hero {
        background: linear-gradient(180deg, #ffffff 0%, #fff8f5 100%);
        border: 2px solid #c2410c;
        border-top: 6px solid #9a3412;
        border-radius: 18px;
        padding: 26px 22px 22px 22px;
        text-align: center;
        margin-bottom: 18px;
        box-shadow: 0 10px 26px rgba(154, 52, 18, 0.10);
    }
    .travel-brand-top-rule {
        display: inline-flex;
        align-items: center;
        gap: 10px;
        font-size: 0.82rem;
        font-weight: 700;
        letter-spacing: 0.22em;
        color: #c2410c;
        border-bottom: 1px solid #fed7aa;
        padding-bottom: 6px;
        margin-bottom: 14px;
    }
    .travel-hero-avatar {
        object-fit: cover;
        object-position: center center;
        background: transparent !important;
        border: none !important;
        outline: none !important;
        box-shadow: none !important;
        filter: none !important;
        border-radius: 50% !important;
        overflow: hidden !important;
        display: block;
        margin: 0 auto;
    }
    .travel-hero-main-lockup {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-wrap: wrap;
        gap: 10px;
        padding: 12px 26px;
        background: linear-gradient(180deg, #ffedd5 0%, #fff7ed 100%);
        border-top: 2px solid #9a3412;
        border-bottom: 2px solid #9a3412;
        box-shadow: 0 2px 6px rgba(154, 52, 18, 0.08);
    }
    .travel-hero-brand-name {
        font-size: 3.3rem;
        font-weight: 900;
        letter-spacing: 0.06em;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        -webkit-text-stroke: 2.2px #9a3412;
        paint-order: stroke fill;
        text-shadow:
            -1.5px -1.5px 0 #9a3412,
             1.5px -1.5px 0 #9a3412,
            -1.5px  1.5px 0 #9a3412,
             1.5px  1.5px 0 #9a3412,
             0px    3px   6px rgba(154, 52, 18, 0.25);
        line-height: 1.25;
    }
    .travel-hero-spirit-part {
        font-size: 2.05rem;
        font-weight: 800;
        letter-spacing: 0.06em;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        -webkit-text-stroke: 1.4px #9a3412;
        paint-order: stroke fill;
        text-shadow:
            -1px -1px 0 #9a3412,
             1px -1px 0 #9a3412,
            -1px  1px 0 #9a3412,
             1px  1px 0 #9a3412,
             0px   2px  4px rgba(154, 52, 18, 0.20);
        line-height: 1.25;
    }
    .travel-hero-subtitle {
        color: #431407;
        font-size: 1.0rem;
        font-weight: 500;
        margin-top: 14px;
        margin-bottom: 0;
    }
    .ojiringo-speech {
        font-size: 1.15rem;
        font-weight: 800;
        color: #b83b24;
    }
    .monetize-card {
        background: linear-gradient(135deg, #fff9f6 0%, #ffefe8 100%);
        border: 1.5px solid #f09a82;
        border-radius: 12px;
        padding: 14px 16px;
        margin-top: 0.8rem;
        margin-bottom: 0.4rem;
    }
    .monetize-title {
        font-size: 1.02rem;
        font-weight: 800;
        color: #b83b24;
        margin-bottom: 4px;
    }
    .monetize-desc {
        font-size: 0.86rem;
        color: #57534e;
        margin-bottom: 10px;
    }
    .share-preview-box {
        background: #fff7f3;
        border: 1px solid #f4c7b4;
        border-radius: 10px;
        padding: 12px 14px;
        font-size: 0.95rem;
        line-height: 1.6;
    }
    @media (max-width: 768px) {
        .block-container { padding-left: 0.85rem; padding-right: 0.85rem; }
        input, textarea { font-size: 16px !important; }
        div[data-testid="stButton"] button {
            width: 100%;
            min-height: 3rem;
            border-radius: 0.7rem;
        }
    }
    .featured-hub-box {
        background: linear-gradient(135deg, #ffffff 0%, #f0f7ff 100%);
        border: 2px solid #0f2c59;
        border-radius: 16px;
        padding: 18px 20px;
        margin-bottom: 14px;
        box-shadow: 0 8px 20px rgba(15, 44, 89, 0.08);
    }
    .winter-hub-box {
        background: linear-gradient(135deg, #fff1f2 0%, #ffe4e6 100%);
    .ski-resort-card {
        background: #ffffff;
        border: 1.5px solid #93c5fd;
        border-top: 4px solid #0f2c59;
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 12px;
        box-shadow: 0 4px 12px rgba(15, 44, 89, 0.05);
    }
    .ski-tag {
        display: inline-block;
        background: #eff6ff;
        border: 1px solid #93c5fd;
        color: #0f2c59;
        font-size: 0.78rem;
        font-weight: 700;
        padding: 3px 10px;
        border-radius: 999px;
        margin-bottom: 6px;
    }
    .deal-highlight-box {
        background: linear-gradient(90deg, #fff1f2 0%, #fff7ed 100%);
        border: 1.5px solid #fb7185;
        border-left: 5px solid #e11d48;
        border-radius: 10px;
        padding: 10px 12px;
        margin: 8px 0 10px 0;
    }
    .deal-highlight-title {
        color: #9f1239;
        font-weight: 800;
        font-size: 0.86rem;
        margin-bottom: 3px;
    }
    .deal-highlight-desc {
        color: #4c0519;
        font-size: 0.83rem;
        margin: 0;
    }
    .rental-alert-box {
        background: #fefce8;
        border: 1px solid #facc15;
        border-left: 4px solid #ca8a04;
        border-radius: 8px;
        padding: 8px 12px;
        font-size: 0.84rem;
        color: #713f12;
        margin: 8px 0 10px 0;
    }
    .featured-hub-badge {
        display: inline-block;
        background: #0f2c59;
        color: #ffffff !important;
        font-size: 0.8rem;
        font-weight: 700;
        padding: 4px 12px;
        border-radius: 999px;
        letter-spacing: 0.08em;
        margin-bottom: 8px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ------------------------------------------------------------------------------
# 6. セッション初期化
# ------------------------------------------------------------------------------
_saved = load_user_settings()
if "travel_origin" not in st.session_state:
    st.session_state.travel_origin = str(_saved.get("origin", ""))
if "travel_gps_request" not in st.session_state:
    st.session_state.travel_gps_request = False
if "travel_gps_notice" not in st.session_state:
    st.session_state.travel_gps_notice = ""

_qp_lat = st.query_params.get("gps_lat")
_qp_lon = st.query_params.get("gps_lon")
if _qp_lat and _qp_lon:
    try:
        _lat_f = float(_qp_lat)
        _lon_f = float(_qp_lon)
        _rev = reverse_geocode_coords(_lat_f, _lon_f)
        st.session_state.travel_origin = _rev["short_label"]
        st.session_state.travel_origin_input = _rev["short_label"]
        st.session_state.travel_gps_notice = f"現在地を反映しました：{_rev['short_label']}（誤差がある場合は出発地欄で微調整できます）"
    except Exception:
        _coord_str = f"{_qp_lat}, {_qp_lon}"
        st.session_state.travel_origin = _coord_str
        st.session_state.travel_origin_input = _coord_str
        st.session_state.travel_gps_notice = f"現在地座標を反映しました：{_coord_str}"
    finally:
        st.session_state.travel_gps_request = False
        try:
            del st.query_params["gps_lat"]
            del st.query_params["gps_lon"]
        except Exception:
            pass
if "travel_spots" not in st.session_state:
    st.session_state.travel_spots = []
if "travel_oneway_km" not in st.session_state:
    st.session_state.travel_oneway_km = 60.0
if "travel_oneway_min" not in st.session_state:
    st.session_state.travel_oneway_min = 90
if "travel_highway_oneway" not in st.session_state:
    st.session_state.travel_highway_oneway = 0
if "travel_transit_oneway" not in st.session_state:
    st.session_state.travel_transit_oneway = 0


def _navigate_to_shop_page() -> None:
    st.session_state["current_page"] = "shop"
    try:
        st.query_params["page"] = "shop"
    except Exception:
        pass
    switched = False
    mono_obj = st.session_state.get("mono_page_obj")
    if mono_obj is not None:
        try:
            st.switch_page(mono_obj)
            switched = True
        except Exception:
            switched = False
    if not switched:
        for page_target in ("app.py", "app_4.py", "app_3.py", "mono_page.py"):
            try:
                st.switch_page(page_target)
                switched = True
                break
            except Exception:
                continue
    st.rerun()


# ------------------------------------------------------------------------------
# 7. ヘッダー＆表示モード切替
# ------------------------------------------------------------------------------
_default_mode = st.session_state.get("shared_global_mode", "🇯🇵 国内マニア向け (Japanese)")
_mode_choices = [
    "🇯🇵 国内マニア向け (Japanese)",
    "🇺🇸 Overseas Fans (English)",
    "🌍 SCRAMBLE MODE (国内×海外 融合)",
]
_mode_idx = _mode_choices.index(_default_mode) if _mode_choices else 0

travel_mode = st.radio(
    "表示モード / Language Mode：",
    _mode_choices,
    index=_mode_idx,
    horizontal=True,
    key="travel_mode_radio",
)
st.session_state["shared_global_mode"] = travel_mode
is_en = travel_mode == "🇺🇸 Overseas Fans (English)"
is_scramble = travel_mode == "🌍 SCRAMBLE MODE (国内×海外 融合)"

_hero_uri = get_ojiringo_circle_data_uri()
st.markdown(
    f"""
    <div class='travel-brand-hero'>
        <div class='travel-brand-top-rule'>{"◆ TRAVEL &amp; ROAD TRIP GUIDE ◆" if (is_en or is_scramble) else "◆ 旅＆お出かけルート・割り勘ガイド ◆"}</div>
    """,
    unsafe_allow_html=True,
)
h_left, h_mid, h_right = st.columns([0.8, 4.4, 0.8])
with h_mid:
    c_icon, c_title = st.columns([1, 5])
    with c_icon:
        if _hero_uri:
            st.markdown(
                f"<img src='{_hero_uri}' class='travel-hero-avatar' style='width:104px; height:104px;' alt='おじリンゴ' />",
                unsafe_allow_html=True,
            )
        else:
            st.markdown("<div style='font-size:4rem; text-align:center;'>🍎</div>", unsafe_allow_html=True)
    with c_title:
        st.markdown(
            """
            <div class='travel-hero-main-lockup' translate='no'>
                <span class='travel-hero-brand-name' translate='no'>しぇあぷる</span>
                <span class='travel-hero-spirit-part' translate='no'>- Japan Spirit -</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.markdown(
    f"""
        <p class='travel-hero-subtitle'>{"~ Plan Japan Road Trips, Touring, Fishing Expeditions, Onsen &amp; Split Travel Costs ~" if is_en else "〜 ツーリング・釣り遠征・キャンプ・日帰り温泉と道の駅グルメのルート＆割り勘プラン共有 〜"}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

top_col1, top_col2 = st.columns([4.2, 1], vertical_alignment="center")
with top_col1:
    ojiringo_uri = get_ojiringo_circle_data_uri()
    if ojiringo_uri:
        avatar_inner = f'<img src="{ojiringo_uri}" alt="おじリンゴ" />'
    else:
        avatar_inner = '<span style="font-size:1.8rem;">🍎</span>'
    banner_speech = (
        'Ojiringo: "Let\x27s hit the road! Plan your route, detours & split costs together!"'
        if is_en
        else "おじリンゴ：「旅に出るっ！ルートも寄り道も、みんなで決めよう！」"
    )
    banner_desc = (
        "Organize road trips, touring, fishing & camping routes, roadside stops, and per-person travel costs in one shareable plan."
        if is_en
        else "ツーリング・釣り遠征・キャンプ・行楽ドライブのルート・立ち寄り・移動コストをまとめて同行者と共有できます。"
    )
    st.markdown(
        f"""
        <div class="ojiringo-banner">
            <div class="ojiringo-avatar">{avatar_inner}</div>
            <div>
                <div class="ojiringo-speech">{banner_speech}</div>
                <div style="font-size:0.92rem; color:#475569; margin-top:4px;">
                    {banner_desc}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with top_col2:
    shop_nav_lbl = (
        "🛍️ Browse Gear"
        if is_en
        else ("🛍️ 物色に行くっ！ / Shop" if is_scramble else "🛍️ 物色に行くっ！")
    )
    if st.button(shop_nav_lbl, key="travel_header_to_shop_btn", use_container_width=True):
        _navigate_to_shop_page()


# ------------------------------------------------------------------------------
# 8. STEP 1: 旅のテーマ＆出発地・目的地（プリセット＋コピペ抽出）
# ------------------------------------------------------------------------------
st.subheader(
    "① Trip Theme & Destination (Select or Paste Route Info)"
    if is_en
    else "① 旅のテーマと行き先（選ぶ＆コピペで一発セット）"
)

col_theme, col_mode = st.columns(2)
with col_theme:
    selected_theme = st.selectbox(
        "Trip / Expedition Style" if is_en else "旅・遠征のスタイル（プリセット）",
        list(TRIP_THEME_PRESETS.keys()),
        format_func=lambda tk: TRIP_THEME_PRESETS[tk]["en_label"] if is_en else tk,
        key="travel_theme_select",
    )
    theme_cfg = TRIP_THEME_PRESETS[selected_theme]
    if is_en:
        st.caption(f"Recommended Detours: {theme_cfg['spot_hints_en']}")
    else:
        st.caption(f"おすすめの寄り道軸：{theme_cfg['spot_hints']}")

with col_mode:
    mode_options = list(TRANSPORT_PRESETS.keys())
    default_mode_idx = mode_options.index(theme_cfg["default_mode"])
    selected_mode = st.selectbox(
        "Transport Mode (Auto-sets fuel & cost defaults)" if is_en else "移動手段（燃費・計算初期値を自動セット）",
        mode_options,
        index=default_mode_idx,
        format_func=lambda mk: TRANSPORT_PRESETS[mk]["en_label"] if is_en else mk,
        key="travel_transport_mode",
    )
    mode_cfg = TRANSPORT_PRESETS[selected_mode]

col_org, col_dst = st.columns(2)
with col_org:
    origin_text = st.text_input(
        "Starting Point (GPS / Saved Home supported)" if is_en else "出発地（現在地取得・保存済み地点の呼び出し対応）",
        value=st.session_state.travel_origin,
        placeholder="e.g. Tokyo Station / Home / Nearest Station" if is_en else "例：東京駅 / 自宅 / 最寄り駅",
        key="travel_origin_input",
    )
    org_btn1, org_btn2, org_btn3 = st.columns(3)
    with org_btn1:
        if st.button("📍 Use Current GPS" if is_en else "📍 現在地を取得", key="get_gps_origin_btn", use_container_width=True):
            st.session_state.travel_gps_request = True
    with org_btn2:
        if st.button("🏠 Load Saved" if is_en else "🏠 保存地点を呼出", key="load_saved_origin_btn", use_container_width=True):
            saved_org = str(load_user_settings().get("origin", "")).strip()
            if saved_org:
                st.session_state.travel_origin = saved_org
                st.session_state.travel_origin_input = saved_org
                st.session_state.travel_gps_notice = (
                    f"Loaded saved origin: {saved_org}"
                    if is_en
                    else f"保存済み出発地を呼び出しました：{saved_org}"
                )
                st.rerun()
            else:
                st.warning("No saved starting point yet." if is_en else "保存済みの出発地がまだありません。")
    with org_btn3:
        if st.button("💾 Save Origin" if is_en else "💾 出発地を保存", key="save_travel_origin_btn", use_container_width=True):
            if origin_text.strip():
                st.session_state.travel_origin = origin_text.strip()
                _saved["origin"] = origin_text.strip()
                save_user_settings(_saved)
                st.success("Saved starting point!" if is_en else "出発地を保存しました。")

    if st.session_state.travel_gps_notice:
        st.info(st.session_state.travel_gps_notice)

    if st.session_state.travel_gps_request:
        st.caption(
            "Please allow location access in your browser dialog."
            if is_en
            else "ブラウザの位置情報許可ダイアログが出たら「許可」を押してください（高精度GPS取得）。"
        )
        components.html(
            """
            <script>
            (function() {
                if (!navigator.geolocation) {
                    alert("このブラウザは位置情報取得に対応していません。");
                    return;
                }
                navigator.geolocation.getCurrentPosition(
                    function(pos) {
                        const lat = pos.coords.latitude.toFixed(6);
                        const lon = pos.coords.longitude.toFixed(6);
                        const url = new URL(window.parent.location.href);
                        url.searchParams.set("gps_lat", lat);
                        url.searchParams.set("gps_lon", lon);
                        window.parent.location.href = url.toString();
                    },
                    function(err) {
                        alert("現在地を取得できませんでした（位置情報の許可設定をご確認ください）。");
                    },
                    { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
                );
            })();
            </script>
            """,
            height=0,
        )

with col_dst:
    destination_text = st.text_input(
        "Destination / Area" if is_en else "目的地・エリア",
        placeholder="e.g. Hakone / Nikko / Izu Peninsula" if is_en else "例：道の駅もてぎ / 磐梯吾妻スカイライン / 霞ヶ浦",
        key="travel_destination_input",
    )

# ------------------------------------------------------------------------------
# 7B. おじリンゴのミニ案内（サイドバー＆ページ内クイックガイド）
# ------------------------------------------------------------------------------
_active_origin = (origin_text or "").strip() or ("TBD" if is_en else "出発地未定")
_active_dest = (destination_text or "").strip() or ("TBD" if is_en else "目的地未定")
_spot_count = len(st.session_state.travel_spots)
_members_val = int(st.session_state.get("travel_member_count", 2) or 2)

theme_display_now = theme_cfg["en_label"] if is_en else selected_theme
mode_display_now = mode_cfg["en_label"] if is_en else selected_mode
tip_display_now = theme_cfg["ojiringo_tip_en"] if is_en else theme_cfg["ojiringo_tip"]

with st.sidebar:
    if st.button(shop_nav_lbl, key="travel_sidebar_to_shop_btn", use_container_width=True):
        _navigate_to_shop_page()
    st.divider()
    if ojiringo_uri:
        st.markdown(
            f"<img src='{ojiringo_uri}' class='travel-hero-avatar' style='width:80px; height:80px;' alt='おじリンゴ' />",
            unsafe_allow_html=True,
        )
    else:
        st.markdown("<div style='font-size:2.6rem; text-align:center;'>🍎</div>", unsafe_allow_html=True)
    st.markdown(
        f"""
        <div style='text-align:center; margin-top:4px; margin-bottom:8px;'>
            <span class='ojiringo-mini-badge'>{"🍎 Ojiringo's Mini Guide" if is_en else "🍎 おじリンゴのミニ案内"}</span>
            <div style='font-size:0.78rem; color:#7c2d12;'>{"Route & Detour Helper" if is_en else "旅ルート＆寄り道お助けメモ"}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if is_en:
        st.markdown(
            f"""
            <div class='ojiringo-mini-guide'>
                <div style='font-weight:800; color:#9a3412; font-size:0.88rem; margin-bottom:4px;'>
                    {html.escape(theme_display_now)}
                </div>
                <div style='font-size:0.84rem; color:#1e293b; line-height:1.5;'>
                    {html.escape(tip_display_now)}
                </div>
                <hr style='border:none; border-top:1px dashed #fdba74; margin:8px 0;' />
                <div style='font-size:0.8rem; color:#431407; line-height:1.5;'>
                    <strong>Current Trip Status:</strong><br>
                    ・Route: {html.escape(_active_origin)} ⇄ {html.escape(_active_dest)}<br>
                    ・Detour Stops: <strong>{_spot_count}</strong> / Group Size: <strong>{_members_val}</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption("💡 Quick Flow: 1. Theme & Destination → 2. Add Stops → 3. Check Split Costs → 4. Copy & Share Plan")
    else:
        st.markdown(
            f"""
            <div class='ojiringo-mini-guide'>
                <div style='font-weight:800; color:#9a3412; font-size:0.88rem; margin-bottom:4px;'>
                    {html.escape(theme_display_now)}
                </div>
                <div style='font-size:0.84rem; color:#1e293b; line-height:1.5;'>
                    {html.escape(tip_display_now)}
                </div>
                <hr style='border:none; border-top:1px dashed #fdba74; margin:8px 0;' />
                <div style='font-size:0.8rem; color:#431407; line-height:1.5;'>
                    <strong>いまのメモ状況：</strong><br>
                    ・ルート：{html.escape(_active_origin)} ⇄ {html.escape(_active_dest)}<br>
                    ・立ち寄り候補：<strong>{_spot_count}件</strong>／参加人数：<strong>{_members_val}名</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption("💡 手順の目安：①テーマ＆行き先 → ②道の駅・温泉など追加 → ③移動費＆割り勘確認 → ④共有テキストコピー")

st.markdown(
    f"""
    <div class='ojiringo-mini-guide'>
        <span class='ojiringo-mini-badge'>{"🍎 Ojiringo's Mini Guide" if is_en else "🍎 おじリンゴのミニ案内"}（{html.escape(theme_display_now)} × {html.escape(mode_display_now)}）</span>
        <div style='font-size:0.9rem; color:#1e293b; line-height:1.55;'>
            {html.escape(tip_display_now)}
            <span style='color:#7c2d12; font-weight:700;'>
                （{"Route" if is_en else "現在のルート"}：{html.escape(_active_origin)} ⇄ {html.escape(_active_dest)}／{f"{_spot_count} stops" if is_en else f"立ち寄り{_spot_count}件"}）
            </span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 外部地図・料金確認リンク
if origin_text.strip() and destination_text.strip():
    q_origin = urllib.parse.quote(origin_text.strip())
    q_dest = urllib.parse.quote(destination_text.strip())
    gmaps_dir_url = (
        f"https://www.google.com/maps/dir/?api=1&origin={q_origin}"
        f"&destination={q_dest}&travelmode={mode_cfg['maps_mode']}"
    )
    dorapura_url = (
        "https://www.google.com/search?q="
        + urllib.parse.quote(f"ドラぷら 高速料金 {origin_text.strip()} {destination_text.strip()}")
    )
    link_c1, link_c2 = st.columns(2)
    with link_c1:
        st.link_button(
            "🗺️ Open Route & Distance in Google Maps" if is_en else "🗺️ Googleマップでルート・距離を見る",
            gmaps_dir_url,
            use_container_width=True,
        )
    with link_c2:
        st.link_button(
            "🛣️ Check Expressway Toll Estimate" if is_en else "🛣️ 高速料金の目安を検索（ドラぷら等）",
            dorapura_url,
            use_container_width=True,
        )

with st.expander(
    "📋 Paste Route Text from Maps / Transit App to Auto-Fill"
    if is_en
    else "📋 地図や乗換案内の共有テキストをコピペして自動反映（手入力削減）",
    expanded=True,
):
    pasted_route_text = st.text_area(
        "Paste copied route details" if is_en else "コピーした経路情報・メモをそのまま貼り付け",
        placeholder="e.g. 1時間45分 (82.5 km) / 1,850円" if is_en else "例：1時間45分 (82.5 km) / 高速料金 1,850円 など",
        height=90,
        key="travel_pasted_route_text",
    )
    if st.button(
        "Auto-Extract Distance, Time & Fare" if is_en else "貼り付けた内容から距離・時間・料金を自動抽出して反映",
        key="apply_pasted_route_btn",
    ):
        parsed = parse_shared_route_text(pasted_route_text)
        applied_items = []
        if parsed["distance_km"] is not None:
            st.session_state.travel_oneway_km = parsed["distance_km"]
            applied_items.append(f"{parsed['distance_km']} km")
        if parsed["duration_min"] is not None:
            st.session_state.travel_oneway_min = parsed["duration_min"]
            applied_items.append(f"{parsed['duration_min']} min" if is_en else f"片道時間 {parsed['duration_min']} 分")
        if parsed["fare_yen"] is not None:
            if selected_mode == "電車・バス（公共交通）":
                st.session_state.travel_transit_oneway = parsed["fare_yen"]
                applied_items.append(f"¥{parsed['fare_yen']:,}")
            else:
                st.session_state.travel_highway_oneway = parsed["fare_yen"]
                applied_items.append(f"¥{parsed['fare_yen']:,}")
        if applied_items:
            st.success(("Applied: " if is_en else "自動反映しました：") + " ／ ".join(applied_items))
        else:
            st.warning(
                "No distance, duration, or fare numbers detected."
                if is_en
                else "距離・時間・料金の数値が見つかりませんでした。下の欄で微調整してください。"
            )


# ------------------------------------------------------------------------------
# 9. STEP 2: 寄り道・立ち寄りスポット
# ------------------------------------------------------------------------------
st.divider()
st.subheader(
    "② Detour & Stop List (Michi-no-Eki, Day Onsen, Local Food & Souvenirs)"
    if is_en
    else "② 立ち寄り・寄り道リスト（道の駅・日帰り温泉・B級グルメ・お土産）"
)

spot_col1, spot_col2, spot_col3 = st.columns([1.2, 2.5, 1.3])
with spot_col1:
    spot_cat_options = (
        ["Michi-no-Eki", "Day Onsen", "Local Gourmet", "Souvenirs", "Sightseeing", "Other"]
        if is_en
        else ["道の駅", "日帰り温泉", "ご当地B級グルメ", "お土産", "絶景・観光", "その他"]
    )
    spot_cat = st.selectbox("Category" if is_en else "ジャンル", spot_cat_options, key="new_spot_cat")
with spot_col2:
    spot_name = st.text_input(
        "Spot Name / Note" if is_en else "スポット名・メモ（コピペ可）",
        placeholder="e.g. Michi-no-Eki Roadside Station & Local Specialties" if is_en else "例：道の駅〇〇（名物の△△丼・お土産チェック）",
        key="new_spot_name",
    )
with spot_col3:
    spot_tag_options = (
        ["On the Way", "Around Destination", "Return Trip", "Candidate"]
        if is_en
        else ["行きに立ち寄り", "現地周辺", "帰りに立ち寄り", "候補（相談中）"]
    )
    spot_tag = st.selectbox("Timing" if is_en else "立ち寄り区分", spot_tag_options, key="new_spot_tag")

if st.button("＋ Add to Stop List" if is_en else "＋ 立ち寄りリストに追加", key="add_spot_btn"):
    if spot_name.strip():
        st.session_state.travel_spots.append({
            "区分": spot_tag,
            "ジャンル": spot_cat,
            "スポット・メモ": spot_name.strip(),
        })
        st.rerun()

if destination_text.strip():
    with st.expander(
        "🔍 Auto-Search Nearby Michi-no-Eki, Day Onsen & Highway IC"
        if is_en
        else "🔍 目的地周辺の「道の駅・日帰り温泉・高速IC」を地図データから自動検索"
    ):
        st.caption(
            "Queries OpenStreetMap for the destination only (your home origin is never sent)."
            if is_en
            else "ボタンを押した時だけ目的地名をOpenStreetMapへ送信します（自宅住所は送信しません）。"
        )
        if st.button("Search Nearby Spots" if is_en else "周辺候補を検索する", key="search_dest_osm_btn"):
            try:
                with st.spinner("Searching nearby spots..." if is_en else "周辺スポットを検索中…"):
                    geo = geocode_destination(destination_text.strip())
                    if not geo:
                        st.warning("Destination not found. Try adding city/prefecture." if is_en else "目的地を特定できませんでした。市町村名などを補ってください。")
                    else:
                        st.session_state["dest_osm_places"] = find_nearby_hubs_and_spots(geo["lat"], geo["lon"])
                        st.session_state["dest_osm_label"] = geo["display_name"]
            except Exception as exc:
                st.error(f"Search error: {exc}" if is_en else f"検索エラー：{exc}")

        osm_places = st.session_state.get("dest_osm_places", [])
        if osm_places:
            st.caption(f"{'Base' if is_en else '検索基準'}：{st.session_state.get('dest_osm_label', '')}")
            for idx, place in enumerate(osm_places[:12]):
                p_c1, p_c2 = st.columns([4, 1])
                with p_c1:
                    q_map = urllib.parse.quote(f"{place['名称']} {place['緯度']},{place['経度']}")
                    st.markdown(
                        f"- **[{place['種類']}]** [{place['名称']}](https://www.google.com/maps/search/?api=1&query={q_map})（約{place['直線距離']} km）"
                    )
                with p_c2:
                    if st.button("Add" if is_en else "リストへ追加", key=f"add_osm_spot_{idx}"):
                        cat_map = {
                            "道の駅・SA/PA": "Michi-no-Eki" if is_en else "道の駅",
                            "日帰り温泉・入浴": "Day Onsen" if is_en else "日帰り温泉",
                            "高速道路IC": "Other" if is_en else "その他",
                            "駅": "Other" if is_en else "その他",
                        }
                        st.session_state.travel_spots.append({
                            "区分": "Candidate" if is_en else "候補（相談中）",
                            "ジャンル": cat_map.get(place["種類"], "Other" if is_en else "その他"),
                            "スポット・メモ": f"{place['名称']}（{place['種類']}・約{place['直線距離']}km）",
                        })
                        st.rerun()

if st.session_state.travel_spots:
    for idx_s, s in enumerate(st.session_state.travel_spots, start=1):
        st.markdown(
            f"{idx_s}. **[{html.escape(str(s['区分']))} / {html.escape(str(s['ジャンル']))}]** {html.escape(str(s['スポット・メモ']))}"
        )
    if st.button("Clear Stop List" if is_en else "立ち寄りリストをクリア", key="clear_spots_btn"):
        st.session_state.travel_spots = []
        st.rerun()
else:
    st.info(
        "Added stops automatically appear in the shareable itinerary below."
        if is_en
        else "立ち寄りスポットを追加すると、下の「同行者共有テキスト」に自動反映されます。"
    )


# ------------------------------------------------------------------------------
# 10. STEP 3: 移動コスト概算＆レンタカー・宿泊予約導線
# ------------------------------------------------------------------------------
st.divider()
st.subheader(
    "③ Travel Cost Estimate & Hotel / Rental Car Check"
    if is_en
    else "③ 移動コスト概算 ＆ レンタカー・宿の予約チェック"
)

c_d1, c_d2, c_d3 = st.columns(3)
with c_d1:
    oneway_km = st.number_input(
        "One-Way Distance (km)" if is_en else "片道距離（km）",
        min_value=0.0,
        step=5.0,
        key="travel_oneway_km",
    )
with c_d2:
    oneway_min = st.number_input(
        "One-Way Duration (min)" if is_en else "片道所要時間（分）",
        min_value=0,
        step=10,
        key="travel_oneway_min",
    )
with c_d3:
    member_count = st.number_input(
        "Group Size (For split calculation)" if is_en else "参加人数（割り勘目安用）",
        min_value=1,
        max_value=20,
        value=2,
        step=1,
        key="travel_member_count",
    )

roundtrip_km = oneway_km * 2
roundtrip_min = oneway_min * 2

if selected_mode == "電車・バス（公共交通）":
    transit_oneway = st.number_input(
        "One-Way Fare per Person (JPY)" if is_en else "片道運賃（1人あたり・円）",
        min_value=0,
        step=100,
        key="travel_transit_oneway",
    )
    total_move_cost = int(transit_oneway * 2 * member_count)
    cost_breakdown = (
        f"Round-trip ¥{transit_oneway * 2:,} × {member_count} people"
        if is_en
        else f"公共交通 往復 {transit_oneway * 2:,}円 × {member_count}人"
    )
else:
    f_c1, f_c2, f_c3, f_c4 = st.columns(4)
    with f_c1:
        fuel_eff = st.number_input(
            "Fuel Efficiency (km/L)" if is_en else "燃費目安（km/L）",
            min_value=1.0,
            value=float(mode_cfg["fuel_efficiency"]),
            step=1.0,
            key="travel_fuel_eff",
        )
    with f_c2:
        gas_price = st.number_input(
            "Gas Price (JPY/L)" if is_en else "ガソリン単価（円/L）",
            min_value=0,
            value=int(mode_cfg["gas_price"]),
            step=1,
            key="travel_gas_price",
        )
    with f_c3:
        highway_oneway = st.number_input(
            "One-Way Toll (JPY)" if is_en else "片道高速代（円）",
            min_value=0,
            step=100,
            key="travel_highway_oneway",
        )
    with f_c4:
        rental_total = st.number_input(
            "Total Rental Car Fee (JPY)" if is_en else "レンタカー代（総額・円）",
            min_value=0,
            value=int(mode_cfg["rental_default"]),
            step=500,
            key="travel_rental_total",
        )

    fuel_cost = round((roundtrip_km / fuel_eff) * gas_price) if fuel_eff > 0 else 0
    highway_roundtrip = int(highway_oneway * 2)
    total_move_cost = int(fuel_cost + highway_roundtrip + rental_total)
    if is_en:
        cost_breakdown = (
            f"Gas ~¥{fuel_cost:,} + Tolls ¥{highway_roundtrip:,}"
            + (f" + Rental ¥{rental_total:,}" if rental_total > 0 else "")
        )
    else:
        cost_breakdown = (
            f"ガソリン約{fuel_cost:,}円 ＋ 高速往復{highway_roundtrip:,}円"
            + (f" ＋ レンタカー{rental_total:,}円" if rental_total > 0 else "")
        )

per_person_cost = math.ceil(total_move_cost / member_count) if member_count > 0 else total_move_cost

m_c1, m_c2, m_c3 = st.columns(3)
if is_en:
    m_c1.metric("Round-Trip Distance / Time", f"{roundtrip_km:.1f} km", f"~{roundtrip_min // 60}h {roundtrip_min % 60}m round-trip")
    m_c2.metric("Estimated Total Travel Cost", f"¥{total_move_cost:,}", cost_breakdown)
    m_c3.metric("Estimated Cost per Person", f"¥{per_person_cost:,}", f"Split among {member_count}")
else:
    m_c1.metric("往復距離 / 時間目安", f"{roundtrip_km:.1f} km", f"往復 約{roundtrip_min // 60}時間{roundtrip_min % 60}分")
    m_c2.metric("移動コスト合計目安", f"{total_move_cost:,} 円", cost_breakdown)
    m_c3.metric("1人あたり移動費目安", f"{per_person_cost:,} 円", f"{member_count}人で割った場合")

st.markdown(
    f"""
    <div class="monetize-card">
        <div class="monetize-title">{"💰 Hotels, Ryokan &amp; Rental Car Check" if is_en else "💰 旅の予約・手配チェック（宿泊・レンタカー・現地プラン）"}</div>
        <div class="monetize-desc">
            {"Compare hotels, hot spring ryokan and rental car options tailored to your destination (PR)." if is_en else "目的地や移動スタイルに合わせて、宿・日帰り温泉・レンタカーの空き状況や料金をすぐ比較できます。"}
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)
affiliate_links = build_affiliate_links(
    destination=destination_text,
    theme_label=selected_theme,
    is_rental_mode=bool(mode_cfg.get("is_rental", False)),
    is_en=is_en,
)
link_cols = st.columns(len(affiliate_links))
for idx_link, item in enumerate(affiliate_links):
    with link_cols[idx_link]:
        st.link_button(item["label"], item["url"], use_container_width=True)


st.divider()
st.subheader("🎿 ゲレンデ＆温泉宿・新幹線駅レンタカー案内")
st.markdown(
    """
    <div class='featured-hub-box winter-hub-box'>
        <span class='featured-hub-badge'>❄️ ウィンターリゾート＆アクセス案内</span>
        <h4 style='margin:4px 0 8px 0; color:#0f2c59;'>🎿 滑走（リフト・ゴンドラ・コース）＋ランチ＋宿泊・温泉＆新幹線駅レンタカー</h4>
        <p style='margin:0; font-size:0.92rem; color:#1e293b;'>
            <strong>「滑走（リフト・ゴンドラ・コース）＋ランチ＋宿泊・温泉（♨️）」</strong>と<strong>お得なセットプラン・宿泊者向けリフト割引</strong>をご案内します。
            乗り継ぎが多いエリアでは、<strong>レンタカー地図</strong>と<strong>レンタカー予約</strong>を分けてご案内します。
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

SKI_RESORT_PROFILES = [
    {
        "id": "gala_yuzawa",
        "resort_jp": "GALA湯沢スキー場（新潟・湯沢エリア）",
        "access_tag": "⚡ 新幹線直結でラクラク ／ 短期滞在・初滑り向け",
        "access_note": "東京方面から新幹線で直結しやすく、乗り継ぎの手間を抑えて短時間でも滑りやすいゲレンデです。",
        "lift_gondola_run": "ゴンドラ＆各種リフト・コース（初級〜中級まで多彩なバーンと眺望ルート）",
        "snow_pr": "都市部からのアクセスとゲレンデ・レンタル設備のまとまりが良く、日帰り〜1泊でも動きやすいのが魅力です。",
        "lunch_onsen_stay": "ランチ：ゲレンデでの温かいラーメンやカツカレー、新潟のご当地丼ぶり ／ 宿泊・温泉：湯沢温泉のホテル・旅館でゆったり入浴＆宿泊。",
        "deal_title": "🔥 お得情報：リフト＋ゴンドラ＋レンタルセット＆宿泊者向けリフト割引",
        "deal_detail": "越後湯沢・湯沢温泉エリアの宿泊先をチェック！リフト・ゴンドラ券付きプランや宿泊者向けの割引・特典プランをまとめて探せます。",
        "needs_rental": False,
        "shinkansen_station": "",
        "stay_query": "越後湯沢 温泉 宿泊 リフト券",
        "lift_query": "GALA湯沢 リフト券 レンタル",
    },
    {
        "id": "hakuba_happo",
        "resort_jp": "白馬八方尾根スキー場（長野・白馬エリア）",
        "access_tag": "🏔️ ビッグスケール＆連泊向き ／ 本格派・ロングラン",
        "access_note": "新幹線直結ゲレンデに比べると乗り継ぎや移動の手間はかかりますが、北アルプスの雄大な景色とロングランをじっくり楽しめます。",
        "lift_gondola_run": "ゴンドラ1基＋リフト22基・全16コース、最大滑走距離8,000m・標高差1,071m",
        "snow_pr": "標高差のあるダイナミックなコース構成とロングクルージングが魅力の本格スノーリゾートです。",
        "lunch_onsen_stay": "ランチ：山小屋・ゲレ食のカレー・麺類・とんかつなど ／ 宿泊・温泉：白馬八方・和田野エリアのホテル・ロッジ・温泉宿で連泊ステイ。",
        "deal_title": "🔥 お得情報：連泊セットプラン・リフト券パック＆宿泊者向け割引",
        "deal_detail": "白馬八方・和田野周辺のホテル・ロッジ・温泉宿をチェック！リフト券付きパックや連泊・早割などの宿泊者向け特典を確認できます。",
        "needs_rental": True,
        "shinkansen_station": "長野駅・糸魚川駅",
        "stay_query": "白馬 八方 温泉 ホテル 宿泊 リフト券",
        "lift_query": "白馬八方尾根 リフト券",
    },
    {
        "id": "zao_onsen",
        "resort_jp": "蔵王温泉スキー場（山形・蔵王エリア）",
        "access_tag": "❄️ 樹氷＆温泉宿ステイ ／ 温泉重視の旅に",
        "access_note": "山形新幹線とレンタカーを組み合わせると、宿や立ち寄りスポット・帰路の寄り道まで自分のペースで回りやすくなります。",
        "lift_gondola_run": "ロープウェイ＆リフトで高標高エリアへアクセス、初級から上級まで幅広いコース",
        "snow_pr": "冬の樹氷シーズンや雪質、歴史ある温泉街の雰囲気を一度に楽しめる人気エリアです。",
        "lunch_onsen_stay": "ランチ：温かい麺類や山形グルメ ／ 宿泊・温泉：蔵王温泉の旅館・ホテルで源泉かけ流しなどの温泉と宿泊を満喫。",
        "deal_title": "🔥 お得情報：温泉宿＋ロープウェイ／リフトパック＆宿泊者特典",
        "deal_detail": "蔵王温泉の旅館・ホテルをチェック！リフト・ロープウェイ券付きプランや温泉宿ならではの宿泊特典プランを探せます。",
        "needs_rental": True,
        "shinkansen_station": "山形駅",
        "stay_query": "蔵王温泉 旅館 ホテル 宿泊 リフト券",
        "lift_query": "蔵王温泉スキー場 リフト券 ロープウェイ",
    },
    {
        "id": "niseko_hirafu",
        "resort_jp": "ニセコ東急 グラン・ヒラフ（北海道・ニセコエリア）",
        "access_tag": "🌨️ 極上パウダースノー＆滞在型 ／ 連泊・雪質重視",
        "access_note": "豊富な降雪と多彩なコース・宿泊施設がそろい、滞在型のウィンタートリップにぴったりなスノーエリアです。",
        "lift_gondola_run": "全30コース・リフト15基、最長滑走距離5,300mの多彩なレイアウト",
        "snow_pr": "良質な雪とロングコース、ヒラフエリアのホテル・コンドミニアム・温泉が揃う人気リゾートです。",
        "lunch_onsen_stay": "ランチ：ラーメン・丼もの・ゲレンデグルメなど ／ 宿泊・温泉：ニセコ・ヒラフ周辺のホテル・コンドミニアムと温泉でリラックス。",
        "deal_title": "🔥 お得情報：宿泊＋リフト券・レンタルセット＆連泊プラン",
        "deal_detail": "ニセコ・ヒラフ周辺のホテル・コンドミニアムをチェック！リフト券やレンタル付きプラン、連泊向けのお得な宿泊プランを確認できます。",
        "needs_rental": False,
        "shinkansen_station": "",
        "stay_query": "ニセコ ヒラフ 温泉 ホテル 宿泊 リフト券",
        "lift_query": "ニセコ グランヒラフ リフト券 レンタル",
    },
]

for idx_r in range(0, len(SKI_RESORT_PROFILES), 2):
    row_resorts = SKI_RESORT_PROFILES[idx_r : idx_r + 2]
    r_cols = st.columns(len(row_resorts))
    for col_i, r_info in enumerate(row_resorts):
        with r_cols[col_i]:
            st.markdown(
                f"""
                <div class='ski-resort-card'>
                    <span class='ski-tag'>{r_info['access_tag']}</span>
                    <h4 style='margin:4px 0 8px 0; color:#0f2c59;'>{r_info['resort_jp']}</h4>
                    <p style='margin:0 0 6px 0; font-size:0.88rem; color:#1e293b;'><strong>🚡 滑走（リフト・ゴンドラ・コース）：</strong> {r_info['lift_gondola_run']}</p>
                    <p style='margin:0 0 6px 0; font-size:0.88rem; color:#1e293b;'><strong>❄️ ゲレンデ＆アクセス：</strong> {r_info['snow_pr']} {r_info['access_note']}</p>
                    <p style='margin:0 0 8px 0; font-size:0.88rem; color:#881337;'><strong>♨️ ランチ＆宿泊・温泉：</strong> {r_info['lunch_onsen_stay']}</p>
                    <div class='deal-highlight-box'>
                        <div class='deal-highlight-title'>{r_info['deal_title']}</div>
                        <p class='deal-highlight-desc'>{r_info['deal_detail']}</p>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            stay_url = build_hotel_search_url(
                r_info["stay_query"],
                resort_info=r_info,
                mode_label="🇯🇵 国内マニア向け (Japanese)",
            )
            lift_url = build_ski_activity_url(r_info["lift_query"])

            if r_info["needs_rental"]:
                rental_map_url = build_rental_car_url(r_info["shinkansen_station"])
                rental_book_url = build_rental_car_booking_url(r_info["shinkansen_station"])
                st.markdown(
                    f"""
                    <div class='rental-alert-box'>
                        <strong>🚗 新幹線＋レンタカー案内：</strong> 乗り継ぎの手間がかかるエリアのため、<strong>{r_info['shinkansen_station']}</strong>周辺でのレンタカー利用も便利です。宿・温泉・ランチへの移動に活用できます。
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                b_c1, b_c2, b_c3, b_c4 = st.columns(4)
                with b_c1:
                    st.link_button("🏨 宿泊・温泉プラン", stay_url, type="primary", use_container_width=True)
                with b_c2:
                    st.link_button("🎿 リフト・ゲレンデ情報", lift_url, use_container_width=True)
                with b_c3:
                    st.link_button("🗺️ レンタカー地図", rental_map_url, use_container_width=True)
                with b_c4:
                    st.link_button("🚗 レンタカー予約", rental_book_url, use_container_width=True)
            else:
                b_c1, b_c2 = st.columns(2)
                with b_c1:
                    st.link_button("🏨 宿泊・温泉プラン", stay_url, type="primary", use_container_width=True)
                with b_c2:
                    st.link_button("🎿 リフト・ゲレンデ情報", lift_url, use_container_width=True)


# ------------------------------------------------------------------------------
# 11. STEP 4: 同行者共有ブロック
# ------------------------------------------------------------------------------
st.divider()
st.subheader(
    "④ Shareable Trip Summary (One-tap copy for group chat)"
    if is_en
    else "④ 同行者への共有プランまとめ"
)

spot_lines_for_share = []
if st.session_state.travel_spots:
    for s in st.session_state.travel_spots:
        spot_lines_for_share.append(f"・[{s['区分']} / {s['ジャンル']}] {s['スポット・メモ']}")
else:
    spot_lines_for_share.append("・(Stops TBD)" if is_en else "・（立ち寄りスポット相談中）")

if is_en:
    share_summary_text = "\n".join([
        "🍎 Sharepile - Japan Spirit - Trip Plan",
        f"■ Style: {theme_display_now}",
        f"■ Route: {origin_text.strip() or 'TBD'} ⇄ {destination_text.strip() or 'TBD'}",
        f"■ Transport: {mode_display_now} (Round-trip ~{roundtrip_km:.1f}km / ~{roundtrip_min // 60}h {roundtrip_min % 60}m)",
        f"■ Est. Travel Cost: Total ~¥{total_move_cost:,} (~¥{per_person_cost:,}/person for {member_count})",
        "■ Planned Stops:",
        *spot_lines_for_share,
    ])
    st.caption("Tap the copy icon in the top-right corner to share with your group.")
else:
    share_summary_text = "\n".join([
        "🍎 しぇあぷる「旅に出るっ！」プラン共有",
        f"■ テーマ：{selected_theme}",
        f"■ ルート：{origin_text.strip() or '出発地未定'} ⇄ {destination_text.strip() or '目的地未定'}",
        f"■ 移動手段：{selected_mode}（往復 約{roundtrip_km:.1f}km / 約{roundtrip_min // 60}時間{roundtrip_min % 60}分）",
        f"■ 移動費目安：合計 約{total_move_cost:,}円（1人あたり 約{per_person_cost:,}円 / {member_count}名）",
        "■ 立ち寄り・寄り道候補：",
        *spot_lines_for_share,
    ])
    st.caption("右上のコピーアイコンでLINEやグループチャットにそのまま貼れます。")

st.code(share_summary_text, language="text")


# ==============================================================================
# 12. 移設ブロック用ヘルパー＆データ連動定義（app.py からの移設分）
# ==============================================================================
from datetime import datetime
import os
import subprocess
import uuid
import streamlit.components.v1 as _st_components

st.markdown(
    """
    <style>
    .onsen-trip-badge {
        display: inline-block;
        background: #fff1f2;
        border: 1px solid #fda4af;
        color: #9f1239;
        border-radius: 8px;
        padding: 6px 12px;
        font-size: 0.88rem;
        font-weight: 600;
        margin-bottom: 8px;
    }
    .suggest-guide-box {
        background: #f0f9ff;
        border: 1px solid #7dd3fc;
        border-radius: 10px;
        padding: 10px 14px;
        margin: 8px 0 12px 0;
        font-size: 0.88rem;
        color: #0c4a6e;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

os.makedirs(UPLOAD_DIR if "UPLOAD_DIR" in globals() else "uploads", exist_ok=True)



DATA_FILE = "shareple_data.json"

UPLOAD_DIR = "uploads"

SEASON_PROFILES = {
    "dec_jan_fukubukuro": {
        "label": "🎍 12〜1月：年末予約＆初売り福袋",
        "months": [12, 1],
        "badge": "🎍 YEAR-END PRE-ORDER & NEW YEAR / Fukubukuro (Lucky Bags)",
        "title_jp": "🎍 12〜1月「年末予約＆初売り福袋（Fukubukuro）」お宝ハンティング特集",
        "title_en": "🎍 Dec–Jan Year-End Pre-Order & New Year 'Fukubukuro' (Lucky Bags) Guide",
        "desc_jp": "12月のオンライン先行予約〜1月の初売りまで！職人工具・釣り具・アウトドアギア・懐ゲーの福箱や初売りセールを国内通販＆海外転送（Buyee・eBay）で一気にチェック！",
        "desc_en": "Start early in Dec for pre-orders through Jan New Year sales! Hunt mystery Lucky Bags (Fukubukuro) for Japanese tools, fishing lures, camping gear & retro games via Rakuten, Amazon, Buyee & eBay.",
        "ojiringo_jp": "「12月の年末予約から1月の初売りまで『福袋（Fukubukuro）』の季節だ！海外ファンにも人気だから、到着日数・手数料・電池制限も確認しつつお宝をチェックしてみよう！」",
        "ojiringo_en": '"From Dec pre-orders to Jan New Year sales, Fukubukuro season is on! Check estimated delivery, fees & battery rules before grabbing J-Tools, lures, camp gear & retro games!"',
        "hashtag_jp": "#しぇあぷる #年末予約 #初売り #福袋 #工具福袋 #釣り具福袋 #アウトドア福袋 #懐ゲー",
        "hashtag_en": "#Sharepile #Fukubukuro #JapanLuckyBag #JTools #JapaneseFishing #RetroGames",
    },
    "spring_touring_fishing": {
        "label": "🏍️ 2〜4月：春ツーリング＆釣り",
        "months": [2, 3, 4],
        "badge": "🌸 SPRING RIDE & CAST / Touring & Fishing Season",
        "title_jp": "🏍️ 春の始動！カブツーリング整備＆ソルト・渓流ルアー解禁ガイド",
        "title_en": "🌸 Spring Kickoff: Super Cub Touring & Japanese Fishing Tackle Guide",
        "desc_jp": "寒さが緩む2〜4月は愛車の春メンテと釣行シーズン開幕！ハンターカブ・スーパーカブのカスタムパーツや実績ルアー・リールを相場比較＆地元探し。",
        "desc_en": "Gear up for spring rides and fishing trips in Japan! Explore Super Cub / Hunter Cub touring parts and JDM lures & reels.",
        "ojiringo_jp": "「春風を感じたらカブのオイル交換とルアー補充だ！道の駅グルメ＆日帰り温泉を組み合わせた春ツーリングへ出かけよう！」",
        "ojiringo_en": '"Spring is here! Time to tune up your Super Cub and restock JDM fishing lures before hitting coastal roads and local onsen."',
        "hashtag_jp": "#しぇあぷる #カブ主 #スーパーカブ #春ツーリング #釣り #ルアーフィッシング",
        "hashtag_en": "#Sharepile #SuperCub #HunterCub #JapanTouring #JDMFishing #SpringFishing",
    },
    "summer_outdoor_tsubame": {
        "label": "⛺ 5〜7月：アウトドア＆燕三条",
        "months": [5, 6, 7],
        "badge": "⛺ OUTDOOR & CRAFT / Captain Stag & Tsubame-Sanjo",
        "title_jp": "⛺ 初夏〜夏のアウトドア！地元「キャプテンスタッグ」＆「ストックバスターズ」特集",
        "title_en": "⛺ Outdoor & Craft Season: CAPTAIN STAG & Tsubame-Sanjo Factory Outlets",
        "desc_jp": "三条発のアウトドアブランド『キャプテンスタッグ（鹿番長）』や、燕三条の聖地『ストックバスターズ』の鍛造ペグ・焚き火ギア・職人包丁を全国＆海外へ発信！",
        "desc_en": "Discover Niigata's outdoor pride CAPTAIN STAG and Tsubame-Sanjo factory outlet Stock Busters—forged stakes, camp cookware & artisan knives.",
        "ojiringo_jp": "「アウトドアの季節は地元・三条の『キャプテンスタッグ（鹿番長）』と『ストックバスターズ』の出番だ！ふるさと納税や海外発送でも見つかるかも！」",
        "ojiringo_en": '"Camping season calls for Niigata\x27s own CAPTAIN STAG gear and Tsubame-Sanjo forged tools from Stock Busters!"',
        "hashtag_jp": "#しぇあぷる #キャプテンスタッグ #鹿番長 #燕三条 #ストックバスターズ #キャンプギア",
        "hashtag_en": "#Sharepile #CaptainStag #TsubameSanjo #StockBusters #JapanCamping #JTools",
    },
    "autumn_onsen_gourmet": {
        "label": "♨️ 8〜10月：日帰り温泉＆グルメ",
        "months": [8, 9, 10],
        "badge": "🍁 ONSEN & LOCAL GOURMET / Autumn Road Trip Guide",
        "title_jp": "♨️ 湯治＆紅葉ドライブ！全国の日帰り温泉×道の駅B級グルメ・お取り寄せ特集",
        "title_en": "♨️ Japan Day Onsen & Roadside Michi-no-Eki Local Food Guide",
        "desc_jp": "残暑の湯治から秋の紅葉ドライブまで！全国の秘湯・日帰り温泉と、もつ煮・へぎそば・焼きまんじゅう・喜多方ラーメン等のご当地グルメ＆宿予約を網羅。",
        "desc_en": "Soak in relaxing hot springs and taste authentic local soul food at roadside Michi-no-Eki stations across Japan.",
        "ojiringo_jp": "「温泉で汗を流した後のB級グルメと道の駅めぐりは最高だな！現地に行けない人もお取り寄せ通販で旅気分を楽しんでみよう！」",
        "ojiringo_en": '"Nothing beats a hot spring soak followed by local soul food at a roadside Michi-no-Eki station!"',
        "hashtag_jp": "#しぇあぷる #日帰り温泉 #道の駅めぐり #B級グルメ #お取り寄せグルメ #紅葉ドライブ",
        "hashtag_en": "#Sharepile #JapanOnsen #MichinoEki #JapaneseFood #JapanRoadTrip",
    },
    "winter_ski_onsen": {
        "label": "🎿 11月〜：ゲレンデ＆温泉宿",
        "months": [11],
        "badge": "❄️ WINTER FEATURE / Japan Winter Resort Deals",
        "title_jp": "🎿 Lift + Lunch + Hotel/Onsen Stay（リフト＋ランチ＋宿泊/温泉）＆お得情報・新幹線駅レンタカー案内",
        "title_en": "🎿 Japan Ski Resorts: Lift + Lunch + Onsen Stay Deals & Shinkansen Car Rental",
        "desc_jp": "海外観光客向けに『滑走（リフト・ゴンドラ）＋ランチ＋宿泊・温泉（♨️）』とお得なセットプラン・宿泊者向けリフト割引をセットで案内！乗り継ぎエリアは新幹線駅レンタカーも連動。",
        "desc_en": "Complete Japan ski packages: Lift passes, mountain lunch, hot spring lodging deals, and Shinkansen station car rentals.",
        "ojiringo_jp": "「冬はゲレンデ＋ランチ＋宿泊/温泉の贅沢コンボやリフトセット割が熱いぞ！乗り継ぎが大変なエリアは新幹線駅からのレンタカー案内もよかったら使ってみてね！」",
        "ojiringo_en": '"Winter in Japan means Lift + Lunch + Hotel/Onsen stays, bundled lift deals, and easy car rentals from nearby Shinkansen stations!"',
        "hashtag_jp": "#しぇあぷる #スキー #スノボ #ゲレンデ #温泉宿 #GALA湯沢 #白馬 #蔵王 #ニセコ",
        "hashtag_en": "#Sharepile #JapanSki #Japow #GALAYuzawa #Hakuba #ZaoOnsen #Niseko",
    },
}

CATEGORY_STYLES = {
    "♨️ 日帰り温泉 (Onsen)": {
        "badge": "【秘湯・名湯＆ご当地グルメ】",
        "accent": "#be123c",
        "is_trip": True,
        "keywords": [
            "温泉", "露天風呂", "サウナ", "秘湯", "日帰り", "銭湯",
            "湯治", "ゆとり館", "道の駅", "スキー", "スノボ", "伊香保", "草津", "越後湯沢", "会津", "箱根", "登別", "ニセコ", "白馬", "蔵王",
        ],
    },
    "🚗 逆輸入車・SUV": {
        "badge": "【オーナーズ極秘メモ】",
        "accent": "#1d4ed8",
        "is_trip": True,
        "keywords": [
            "suv", "4wd", "逆輸入", "usdm", "セコイア", "sequoia",
            "ランクル", "ランドクルーザー", "ジムニー", "jeep", "ジープ",
            "タイヤ", "スタッドレス", "ルーフボックス", "スキーキャリア", "遠征", "車中泊", "レンタカー",
        ],
    },
    "🛠️ 燕三条工具 (J-Tools)": {
        "badge": "【一生モノの逸品】",
        "accent": "#b45309",
        "is_trip": False,
        "keywords": [
            "マキタ", "makita", "電動工具", "工具", "ニッパー", "ペンチ",
            "ドライバー", "レンチ", "インパクト", "ドリル", "ノコギリ",
            "燕三条", "ストックバスターズ", "キャプテンスタッグ", "包丁", "砥石", "ハイコーキ", "bosch", "ボッシュ", "olfa", "silky", "福袋", "初売り",
        ],
    },
    "🎣 釣り (Fishing)": {
        "badge": "【釣果・タックル厳選】",
        "accent": "#0369a1",
        "is_trip": True,
        "keywords": [
            "ルアー", "ピンテール", "ミノー", "ジグ", "ロッド", "リール",
            "釣り", "フィッシング", "ワーム", "エギ", "フック", "シマノ", "ダイワ",
        ],
    },
    "🎮 懐ゲー・懐メロ (Retro)": {
        "badge": "【あの頃の名作アーカイブ】",
        "accent": "#6d28d9",
        "is_trip": False,
        "keywords": [
            "ファミコン", "スーファミ", "レトロ", "懐ゲー", "懐メロ",
            "ゲームボーイ", "プレステ", "レコード", "カセット", "アーケード",
        ],
    },
    "🏍️ カブマニア (Cub)": {
        "badge": "【カスタム・整備録】",
        "accent": "#0f766e",
        "is_trip": True,
        "keywords": [
            "カブ", "スーパーカブ", "ハンターカブ", "クロスカブ", "リトルカブ",
            "cub", "バイク", "マフラー", "キャリア", "整備", "ガレージ", "レストア",
        ],
    },
}

GOURMET_TO_MICHINOEKI = {
    "へぎそば・タレかつ丼": ["道の駅 南魚沼", "道の駅 みつまた", "道の駅 塩沢石打"],
    "もつ煮": ["道の駅 よしおか温泉", "道の駅 霊山たけやま", "道の駅 ばんだい", "道の駅 かつら"],
    "焼きまんじゅう": ["道の駅 霊山たけやま", "道の駅 六合", "道の駅 玉村宿"],
    "水沢うどん": ["道の駅 よしおか温泉", "道の駅 くらぶち小栗の里", "道の駅 霊山たけやま"],
    "へぎそば": ["道の駅 南魚沼", "道の駅 みつまた", "道の駅 塩沢石打"],
    "タレかつ丼": ["道の駅 南魚沼", "道の駅 國上", "道の駅 燕三条地場産センター"],
    "背脂ラーメン": ["道の駅 國上", "道の駅 燕三条地場産センター", "道の駅 SORAIRO国上"],
    "喜多方ラーメン": ["道の駅 喜多の郷", "道の駅 ばんだい", "道の駅 会津柳津"],
    "あんこう鍋・あん肝": ["道の駅 かつら", "道の駅 日立おさかなセンター周辺", "道の駅 みと"],
    "ジンギスカン・海鮮": ["道の駅 ニセコビュープラザ", "道の駅 うとろ・シリエトク", "道の駅 摩周温泉"],
    "飛騨牛・高山ラーメン": ["道の駅 ななもり清見", "道の駅 ひだ朝日村", "道の駅 飛騨街道なぎさ"],
    "讃岐うどん・骨付鳥": ["道の駅 滝宮", "道の駅 源平の里むれ", "道の駅 恋人の聖地宇多津臨海パーク"],
    "ちゃんぽん・地鶏グルメ": ["道の駅 むなかた", "道の駅 阿蘇", "道の駅 ゆふいん"],
}

DESTINATION_SUGGESTIONS = {
    "越後湯沢・魚沼（新潟）": {
        "gourmet": ["へぎそば・タレかつ丼", "へぎそば", "タレかつ丼", "笹だんご"],
        "michinoeki": ["道の駅 南魚沼", "道の駅 みつまた", "道の駅 ゆのたに", "道の駅 塩沢石打"],
        "sample_title": "GALA Yuzawa Snow Resort (Niigata) — Lift + Lunch + Onsen Stay",
        "sample_memo": "Easy Shinkansen access from Tokyo makes GALA Yuzawa ideal for short stays and first-time visitors. Enjoy gondola and lift runs, warm mountain lunch (ramen, katsu curry, or local Niigata rice bowls), and a relaxing stay at a Yuzawa Onsen hotel or ryokan.",
    },
    "燕三条・弥彦（新潟）": {
        "gourmet": ["背脂ラーメン", "タレかつ丼", "カレー中華そば", "笹だんご"],
        "michinoeki": ["道の駅 國上", "道の駅 燕三条地場産センター", "道の駅 SORAIRO国上", "道の駅 じょんのびの里高柳"],
        "sample_title": "燕三条・弥彦エリア 温泉＆キャプテンスタッグ・ストックバスターズ巡り",
        "sample_memo": "地元のアウトドアブランド『キャプテンスタッグ』や『ストックバスターズ』の職人ツール・刃物巡りとあわせて楽しみたい弥彦・燕三条の温泉と背脂ラーメン。",
    },
    "白馬エリア（長野・八方尾根）": {
        "gourmet": ["信州そば・おやき", "山賊焼き・カレー", "ソースカツ丼", "信州味噌ラーメン"],
        "michinoeki": ["道の駅 白馬", "道の駅 小谷", "道の駅 ぽかぽかランド美麻", "道の駅 アルプス安曇野ほりがねの里"],
        "sample_title": "Hakuba Happo-One Lift + Lunch + Onsen Stay & Rental Car Route",
        "sample_memo": "8,000m max run and 1,071m drop; rent a car from Nagano or Itoigawa Shinkansen station for flexible lodge and onsen stays.",
    },
    "蔵王温泉エリア（山形）": {
        "gourmet": ["山形牛・芋煮", "米沢牛・ラーメン", "玉こんにゃく", "だだちゃ豆スイーツ"],
        "michinoeki": ["道の駅 やまがた蔵王", "道の駅 むらやま", "道の駅 天童温泉", "道の駅 寒河江"],
        "sample_title": "Zao Onsen Snow Monsters + Lift + Lunch + Ryokan Stay",
        "sample_memo": "Pair Yamagata Shinkansen and rental car with ropeway runs, warm lunch, and a cozy overnight Zao Onsen stay.",
    },
    "北海道エリア（ニセコ・登別・道東等）": {
        "gourmet": ["ジンギスカン・海鮮", "スープカレー", "豚丼", "ザンギ"],
        "michinoeki": ["道の駅 ニセコビュープラザ", "道の駅 うとろ・シリエトク", "道の駅 摩周温泉", "道の駅 あしょろ銀河ホール21"],
        "sample_title": "Niseko Grand Hirafu Lift + Lunch + Onsen Stay Guide",
        "sample_memo": "30 courses, 15 lifts and up to 5,300m run; enjoy powder snow, hearty lunch, and Niseko hotel and onsen stays.",
    },
    "伊香保・草津（群馬）": {
        "gourmet": ["もつ煮", "水沢うどん", "焼きまんじゅう", "湯の花まんじゅう"],
        "michinoeki": ["道の駅 よしおか温泉", "道の駅 霊山たけやま", "道の駅 六合", "道の駅 くらぶち小栗の里"],
        "sample_title": "伊香保・草津エリア 立ち寄り湯＆もつ煮・焼きまんじゅう",
        "sample_memo": "冷えた体を温める名湯・立ち寄り湯と、帰り道に楽しめるもつ煮や焼きまんじゅう・道の駅グルメ。",
    },
    "会津・裏磐梯（福島）": {
        "gourmet": ["喜多方ラーメン", "もつ煮", "ソースカツ丼", "わっぱ飯"],
        "michinoeki": ["道の駅 喜多の郷", "道の駅 ばんだい", "道の駅 会津柳津", "道の駅 猪苗代"],
        "sample_title": "会津・裏磐梯エリア 温泉＆雪見ドライブグルメ",
        "sample_memo": "雪見の温泉や会津ドライブを支える冬装備と、帰りに味わいたい喜多方ラーメンやもつ煮。",
    },
    "水戸・大洗・那珂湊（茨城）": {
        "gourmet": ["あんこう鍋・あん肝", "もつ煮", "スタミナラーメン", "那珂湊海鮮丼"],
        "michinoeki": ["道の駅 かつら", "道の駅 みと", "道の駅 常陸太田", "道の駅 日立おさかなセンター周辺"],
        "sample_title": "水戸・大洗・那珂湊エリア 立ち寄り湯＆海幸・ご当地グルメ",
        "sample_memo": "冬の海幸や立ち寄り湯と、ドライブ帰りに立ち寄りたい道の駅・ご当地グルメ。",
    },
    "箱根・湘南・伊豆（神奈川・静岡）": {
        "gourmet": ["小田原かまぼこ・アジフライ", "富士宮やきそば", "桜えび・生しらす丼", "もつ煮"],
        "michinoeki": ["道の駅 箱根峠", "道の駅 伊東マリンタウン", "道の駅 朝霧高原", "道の駅 足柄・金太郎のふるさと"],
        "sample_title": "箱根・伊豆エリア 温泉ドライブ＆海幸・ご当地グルメ",
        "sample_memo": "箱根・伊豆の温泉ドライブと、海幸・ご当地グルメや道の駅での立ち寄りメモ。",
    },
    "北陸・飛騨高山エリア（富山・石川・福井・岐阜）": {
        "gourmet": ["飛騨牛・高山ラーメン", "氷見うどん・海鮮", "ソースカツ丼（福井）", "金沢カレー"],
        "michinoeki": ["道の駅 ななもり清見", "道の駅 ひだ朝日村", "道の駅 氷見", "道の駅 越前たけふ"],
        "sample_title": "北陸・飛騨高山エリア 温泉＆ローカルグルメ・道の駅巡り",
        "sample_memo": "山間部や北陸の温泉・雪道ドライブと、帰りに楽しみたい飛騨・北陸のご当地グルメ。",
    },
    "関西・中国四国エリア（京都・兵庫・瀬戸内等）": {
        "gourmet": ["讃岐うどん・骨付鳥", "明石焼き・たこ焼き", "尾道ラーメン", "蒜山やきそば"],
        "michinoeki": ["道の駅 滝宮", "道の駅 源平の里むれ", "道の駅 あわじ", "道の駅 笠岡ベイファーム"],
        "sample_title": "関西・中国四国エリア 立ち寄り湯＆ご当地グルメ巡り",
        "sample_memo": "立ち寄り湯や瀬戸内・関西ドライブと、地元で味わいたいご当地グルメ＆道の駅メモ。",
    },
    "九州・沖縄エリア（福岡・大分・熊本・沖縄等）": {
        "gourmet": ["ちゃんぽん・地鶏グルメ", "だご汁・とり天", "馬刺し・太平燕", "ソーキそば・タコライス"],
        "michinoeki": ["道の駅 むなかた", "道の駅 阿蘇", "道の駅 ゆふいん", "道の駅 かでな"],
        "sample_title": "九州・沖縄エリア 温泉・ドライブ＆ローカルグルメ巡り",
        "sample_memo": "温泉や絶景ドライブと、旅の途中で立ち寄りたい道の駅・ご当地グルメの推しポイント。",
    },
}

QUICK_PRESETS = [
    {
        "label": "🎍 年末予約＆初売り福袋",
        "category": "🛠️ 燕三条工具 (J-Tools)",
        "destination": "燕三条・弥彦（新潟）",
        "title": "【12〜1月 年末予約＆初売り福袋】職人工具・釣り具・キャプテンスタッグ・懐ゲー 福箱",
        "gourmet": "背脂ラーメン",
        "michinoeki": "道の駅 燕三条地場産センター",
        "comment": "12月のオンライン先行予約〜1月の初売りまで！非バッテリー職人工具・釣り具ルアー・アウトドア（鹿番長）・懐ゲーの福箱を楽天・Amazon予約＆海外向けBuyee・eBayで一斉チェック。",
    },
    {
        "label": "🎿 GALA湯沢 Lift+Lunch+Stay",
        "category": "♨️ 日帰り温泉 (Onsen)",
        "destination": "越後湯沢・魚沼（新潟）",
        "title": "GALA Yuzawa Snow Resort (Niigata) — Lift + Lunch + Onsen Stay",
        "gourmet": "へぎそば・タレかつ丼",
        "michinoeki": "道の駅 みつまた",
        "comment": "Easy Shinkansen access from Tokyo makes GALA Yuzawa ideal for short stays and first-time visitors. Enjoy gondola and lift runs, warm mountain lunch (ramen, katsu curry, or local Niigata rice bowls), and a relaxing stay at a Yuzawa Onsen hotel or ryokan.",
    },
    {
        "label": "⛺ 燕三条・キャプテンスタッグ",
        "category": "🛠️ 燕三条工具 (J-Tools)",
        "destination": "燕三条・弥彦（新潟）",
        "title": "燕三条 キャプテンスタッグ（鹿番長）＆ストックバスターズ ギア巡り",
        "gourmet": "背脂ラーメン",
        "michinoeki": "道の駅 國上",
        "comment": "地元三条のアウトドアブランド『キャプテンスタッグ』や『ストックバスターズ』の職人ツール・刃物・鍛造ペグを厳選！",
    },
    {
        "label": "🏔️ 白馬 Lift+Lunch+Stay+Car",
        "category": "🚗 逆輸入車・SUV",
        "destination": "白馬エリア（長野・八方尾根）",
        "title": "Hakuba Happo-One: Lift + Lunch + Onsen Stay & Shinkansen Rental Car",
        "gourmet": "信州そば・おやき",
        "michinoeki": "道の駅 白馬",
        "comment": "8,000m max run and 1,071m drop; rent a car from Nagano or Itoigawa Shinkansen station for multi-day lodge and onsen stays.",
    },
    {
        "label": "🎮 懐ゲー・懐メロ福箱",
        "category": "🎮 懐ゲー・懐メロ (Retro)",
        "destination": "",
        "title": "スーパーファミコン＆90年代名作ソフト・福袋アーカイブ",
        "gourmet": "",
        "michinoeki": "",
        "comment": "あの頃のレトロゲームや懐メロの相場チェック・海外ファン向けBuyee/eBay比較導線。",
    },
]

def detect_default_season_key(month_num=None):
    m = month_num if month_num is not None else datetime.now().month
    for s_key, s_val in SEASON_PROFILES.items():
        if m in s_val["months"]:
            return s_key
    return "dec_jan_fukubukuro"

def get_michinoeki_for_gourmet(gourmet_text, fallback_list):
    cleaned = (gourmet_text or "").strip()
    if not cleaned:
        return fallback_list
    if cleaned in GOURMET_TO_MICHINOEKI:
        matched = list(GOURMET_TO_MICHINOEKI[cleaned])
        for fb in fallback_list:
            if fb not in matched:
                matched.append(fb)
        return matched
    for g_key, m_list in GOURMET_TO_MICHINOEKI.items():
        if g_key in cleaned or cleaned in g_key:
            matched = list(m_list)
            for fb in fallback_list:
                if fb not in matched:
                    matched.append(fb)
            return matched
    dynamic_cand = [f"道の駅 {cleaned}周辺", f"{cleaned} 立ち寄り直売所・食堂"]
    return dynamic_cand + list(fallback_list)

def get_suggestions_for_destination(dest_text):
    cleaned = (dest_text or "").strip()
    if cleaned in DESTINATION_SUGGESTIONS:
        return DESTINATION_SUGGESTIONS[cleaned]
    area_rules = [
        (["伊香保", "草津", "群馬"], "群馬"),
        (["湯沢", "魚沼", "新潟", "GALA", "gala"], "魚沼"),
        (["白馬", "八方", "hakuba", "長野"], "白馬"),
        (["蔵王", "zao", "山形"], "蔵王"),
        (["燕三条", "弥彦", "ストックバスターズ", "キャプテンスタッグ"], "燕三条"),
        (["会津", "裏磐梯", "猪苗代", "福島"], "会津"),
        (["水戸", "大洗", "那珂湊", "茨城"], "水戸"),
        (["箱根", "伊豆", "湘南", "静岡", "神奈川"], "箱根"),
        (["北海道", "ニセコ", "niseko", "倶知安", "札幌", "登別", "函館", "旭川", "帯広", "釧路"], "北海道"),
        (["高山", "飛騨", "富山", "石川", "金沢", "福井", "岐阜"], "北陸"),
        (["京都", "大阪", "兵庫", "神戸", "岡山", "広島", "香川", "愛媛"], "関西"),
        (["福岡", "大分", "別府", "湯布院", "熊本", "阿蘇", "長崎", "鹿児島", "沖縄"], "九州"),
    ]
    if cleaned:
        low_c = cleaned.lower()
        for terms, target_key in area_rules:
            if any(t.lower() in low_c for t in terms):
                for key, val in DESTINATION_SUGGESTIONS.items():
                    if target_key in key:
                        return val

    base_place = cleaned if cleaned else "行きたい場所"
    return {
        "gourmet": ["もつ煮", f"{base_place} 名物グルメ", "ご当地B級グルメ", "地元ラーメン・定食"],
        "michinoeki": [f"道の駅 {base_place}周辺", f"{base_place} 最寄りの道の駅", "立ち寄り直売所・温泉"],
        "sample_title": f"{base_place} 立ち寄り湯＆ご当地グルメ・道の駅メモ",
        "sample_memo": f"{base_place}エリアの温泉・お出かけを支える装備と、帰りに楽しみたい{base_place}のご当地グルメ＆立ち寄りメモ。",
    }

def generate_travel_and_spot_links(dest_text, gourmet_text, michinoeki_text, mode_label="🇯🇵 国内マニア向け (Japanese)"):
    custom_dest = (dest_text or "").strip()
    custom_food = (gourmet_text or "").strip()
    custom_michi = (michinoeki_text or "").strip()

    if custom_dest:
        area_q = custom_dest
        area_display = custom_dest
    elif custom_michi:
        area_q = custom_michi
        area_display = custom_michi
    else:
        area_q = ""
        area_display = "現在地周辺"

    if mode_label == "🇺🇸 Overseas Fans (English)":
        b_food_q = custom_food if custom_food else (f"{area_q} local food" if area_q else "local food")
        onsen_q = f"{area_q} day onsen" if area_q else "day onsen"
        gas_q = f"{area_q} gas station hours" if area_q else "gas station hours"
        conv_q = f"{area_q} convenience store" if area_q else "convenience store"
    else:
        b_food_q = custom_food if custom_food else (f"{area_q} B級グルメ" if area_q else "B級グルメ")
        onsen_q = f"{area_q} 日帰り温泉" if area_q else "日帰り温泉"
        gas_q = f"{area_q} ガソリンスタンド 営業時間" if area_q else "ガソリンスタンド 営業時間"
        conv_q = f"{area_q} コンビニ" if area_q else "コンビニ"

    return {
        "area_label": area_display,
        "b_food_label": custom_food or "B級グルメ",
        "b_food_url": f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(b_food_q)}",
        "onsen_url": f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(onsen_q)}",
        "gas_url": f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(gas_q)}",
        "conv_url": f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(conv_q)}",
    }

def normalize_category_label(cat_text):
    if not cat_text:
        return list(CATEGORY_STYLES.keys())[0]
    if cat_text in CATEGORY_STYLES:
        return cat_text
    cleaned = cat_text.replace("釣り (釣り)", "釣り (Fishing)")
    for k in CATEGORY_STYLES:
        base_name = k.split(" ")[1] if " " in k else k
        if base_name in cleaned:
            return k
    return list(CATEGORY_STYLES.keys())[0]

def detect_category_from_title(title_text):
    if not title_text:
        return None
    lower_t = title_text.lower()
    for cat_name, style in CATEGORY_STYLES.items():
        for kw in style.get("keywords", []):
            if kw.lower() in lower_t:
                return cat_name
    return None

def generate_shop_links(query_text):
    encoded = urllib.parse.quote(query_text.strip())

    tag_part = f"&tag={urllib.parse.quote(AMAZON_TAG.strip())}" if AMAZON_TAG.strip() else ""
    amazon_url = f"https://www.amazon.co.jp/s?k={encoded}{tag_part}"

    raw_rakuten_search = f"https://search.rakuten.co.jp/search/mall/{encoded}/"
    rakuten_url = wrap_rakuten_affiliate(raw_rakuten_search)

    yahoo_url = build_yahoo_shopping_search_url(query_text)
    jmty_url = f"https://jmty.jp/all/sale?keyword={encoded}"

    raw_buyee = f"https://buyee.jp/item/search/query/{encoded}"
    if BUYEE_AFF_PREFIX.strip():
        prefix = BUYEE_AFF_PREFIX.strip()
        if "url=" in prefix or prefix.endswith("="):
            buyee_url = f"{prefix}{urllib.parse.quote(raw_buyee, safe='')}"
        else:
            buyee_url = f"{prefix}{encoded}"
    else:
        buyee_url = raw_buyee

    camp_part = f"&campid={urllib.parse.quote(EBAY_CAMPID.strip())}" if EBAY_CAMPID.strip() else ""
    ebay_url = f"https://www.ebay.com/sch/i.html?_nkw={encoded}{camp_part}"

    return {
        "amazon": amazon_url,
        "rakuten": rakuten_url,
        "yahoo": yahoo_url,
        "jmty": jmty_url,
        "buyee": buyee_url,
        "ebay": ebay_url,
    }

def get_button_labels(category_label, mode_label, active_season_key="dec_jan_fukubukuro"):
    is_onsen = category_label == "♨️ 日帰り温泉 (Onsen)"
    is_fuku_season = active_season_key == "dec_jan_fukubukuro"
    if mode_label == "🇺🇸 Overseas Fans (English)":
        if is_fuku_season:
            return {
                "buyee": "🎍 Buyee Fukubukuro",
                "ebay": "🇺🇸 eBay (Global Price)",
                "amazon": "🛒 Amazon JP Pre-Order",
                "rakuten": "🛍️ Rakuten Lucky Bag",
                "jmty": "🤝 Local Listing",
            }
        return {
            "buyee": "🌍 Buyee (Bid / Ship)",
            "ebay": "🇺🇸 eBay (Global Price)",
            "amazon": "🛒 Amazon JP (Check)",
            "rakuten": "🛍️ Rakuten (Check)",
            "jmty": "🤝 Local Listing",
        }
    if is_fuku_season:
        return {
            "amazon": "🎍 Amazon予約・初売り",
            "rakuten": "🛍️ 楽天で福袋予約",
            "jmty": "🤝 ジモティーで地元探し",
            "buyee": "🌍 Buyeeで海外チェック",
            "ebay": "🇺🇸 eBayで海外相場",
        }
    if is_onsen:
        return {
            "amazon": "🍜 Amazonでお取り寄せ",
            "rakuten": "🛍️ 楽天でお取り寄せ",
            "jmty": "🤝 ジモティーで地元情報",
            "buyee": "🌍 Buyeeで海外チェック",
            "ebay": "🇺🇸 eBayで海外相場",
        }
    return {
        "amazon": "🛒 Amazonで相場・在庫を見る",
        "rakuten": "🛍️ 楽天でポイント・在庫を見る",
        "jmty": "🤝 ジモティーで地元を探す",
        "buyee": "🌍 Buyeeで海外発送・入札",
        "ebay": "🇺🇸 eBayで世界相場を見る",
    }

def build_sns_share_text(
    title_val,
    category_choice,
    dest_val,
    gourmet_val,
    michinoeki_val,
    comment_val,
    mode_label,
    active_season_key="dec_jan_fukubukuro",
):
    season_info = SEASON_PROFILES.get(active_season_key, SEASON_PROFILES["dec_jan_fukubukuro"])
    clean_t = (title_val or "").strip() or (
        season_info["title_en"] if mode_label == "🇺🇸 Overseas Fans (English)" else season_info["title_jp"]
    )
    lines = []
    if mode_label == "🇺🇸 Overseas Fans (English)":
        lines.append(f"🍎 Sharepile - Japan Spirit -: {clean_t}")
        lines.append(f"🗓️ Season Feature: {season_info['badge']}")
        if dest_val:
            lines.append(f"📍 Area: {dest_val}")
        if gourmet_val:
            lines.append(f"🍜 Local Food: {gourmet_val}")
        if comment_val.strip():
            lines.append(comment_val.strip())
        lines.append("Buyee air shipping ~2–10d after Japan arrival (fee from ~300 JPY; watch Li-ion battery limits). Check Rakuten, Amazon JP, Buyee & eBay (PR).")
        lines.append(season_info["hashtag_en"])
    else:
        lines.append(f"🍎 しぇあぷる - Japan Spirit -：{clean_t}")
        lines.append(f"🗓️ 季節特集：{season_info['label']}")
        if dest_val:
            lines.append(f"📍 行先・エリア：{dest_val}")
        if gourmet_val:
            lines.append(f"🍜 ご当地グルメ：{gourmet_val}")
        if michinoeki_val:
            lines.append(f"🚏 狙い目の道の駅・スポット：{michinoeki_val}")
        if comment_val.strip():
            lines.append(f"📝 推しポイント：{comment_val.strip()}")
        lines.append("楽天・Amazon・Buyee・宿予約＆お取り寄せチェックはこちらから！（PR）")
        lines.append(season_info["hashtag_jp"])
    return "\n".join(lines)

def is_valid_file(filepath):
    if not filepath or not os.path.exists(filepath):
        return False
    try:
        return os.path.getsize(filepath) > 200
    except Exception:
        return False

def save_photo_clean(uploaded_photo):
    if uploaded_photo is None:
        return None
    ext = os.path.splitext(uploaded_photo.name)[1].lower()
    if ext not in [".png", ".jpg", ".jpeg", ".webp", ".gif"]:
        ext = ".png"
    out_path = os.path.join(UPLOAD_DIR, f"photo_{uuid.uuid4().hex[:12]}{ext}")
    with open(out_path, "wb") as f:
        f.write(uploaded_photo.getvalue())
    return out_path if is_valid_file(out_path) else None

def save_video_clean(uploaded_video):
    if uploaded_video is None:
        return None
    ext = os.path.splitext(uploaded_video.name)[1].lower()
    if ext not in [".mp4", ".mov", ".webm", ".m4v"]:
        ext = ".mp4"
    raw_path = os.path.join(UPLOAD_DIR, f"raw_vid_{uuid.uuid4().hex[:10]}{ext}")
    with open(raw_path, "wb") as f:
        f.write(uploaded_video.getvalue())

    edited_path = os.path.join(UPLOAD_DIR, f"vid_{uuid.uuid4().hex[:10]}.mp4")
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                raw_path,
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                edited_path,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20,
            check=False,
        )
        if is_valid_file(edited_path):
            try:
                os.remove(raw_path)
            except Exception:
                pass
            return edited_path
    except Exception:
        pass

    return raw_path if is_valid_file(raw_path) else None

def remove_media_files(item):
    for key in ["image_path", "video_path"]:
        p = item.get(key)
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass


PRODUCT_RETAINED_ITEMS = [
    {
        "category": "🛠️ 燕三条工具 (J-Tools)",
        "title": "【一生モノの逸品】燕三条の聖地「ストックバスターズ」＆地元「キャプテンスタッグ（鹿番長）」ギア厳選",
        "search_keyword": "キャプテンスタッグ 燕三条 工具 包丁",
        "reason": "ストックバスターズ（燕店・上越店）＆三条アウトドアギアの現地・遠征チェック枠（※物ページと重複表示するか、旅ページへ移す候補）",
    },
    {
        "category": "🛠️ 燕三条工具 (J-Tools)",
        "title": "【12〜1月 年末予約＆初売り福袋】職人工具・釣り具・キャプテンスタッグ・懐ゲー 福箱ハンティング",
        "search_keyword": "福袋 予約 初売り 燕三条 工具 釣り具 アウトドア レトロゲーム",
        "reason": "物ページに残す枠",
    },
]

def build_default_items():
    furusato_tsubame = wrap_rakuten_affiliate(
        "https://search.rakuten.co.jp/search/mall/%E7%87%95%E4%B8%89%E6%9D%A1+%E3%81%B5%E3%82%8B%E3%81%95%E3%81%A8%E7%B4%8D%E7%A8%8E+%E5%B7%A5%E5%85%B7+%E5%8C%85%E4%B8%81/"
    )
    return [
        {
            "category": "🛠️ 燕三条工具 (J-Tools)",
            "title": "【12〜1月 年末予約＆初売り福袋】職人工具・釣り具・キャプテンスタッグ・懐ゲー 福箱ハンティング",
            "comment": "12月のオンライン先行予約〜1月の初売りまで！非バッテリー職人工具・釣り具ルアー・アウトドア（鹿番長）・懐ゲーの福箱を楽天・Amazon予約＆海外向けBuyee・eBayで比較できます。",
            "search_keyword": "福袋 予約 初売り 燕三条 工具 釣り具 アウトドア レトロゲーム",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎍 福袋・先行予約会場をチェック",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🛠️ 燕三条工具 (J-Tools)",
            "title": "【一生モノの逸品】燕三条の聖地「ストックバスターズ」＆地元「キャプテンスタッグ（鹿番長）」ギア厳選",
            "comment": "燕三条メーカー約150社が集結するファクトリーアウトレット『ストックバスターズ（燕店・上越店）』と、地元三条のアウトドアブランド『キャプテンスタッグ』の定番ギア！ふるさと納税やAmazon・Buyee・eBayからチェック可能。",
            "search_keyword": "キャプテンスタッグ 燕三条 工具 包丁",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "https://www.stockbusters.jp/",
            "affiliate_url": furusato_tsubame,
            "affiliate_label": "🎁 燕三条 ふるさと納税（工具・アウトドア）を見る",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "♨️ 日帰り温泉 (Onsen)",
            "title": "【秘湯・名湯＆ご当地グルメ】群馬・伊香保＆草津エリア立ち寄り湯×もつ煮・焼きまんじゅう",
            "comment": "冷えた体に染み込む源泉と、もつ煮や焼きまんじゅうを狙える道の駅＆お取り寄せルート。お土産や自宅用のお取り寄せもすぐ探せます。",
            "search_keyword": "もつ煮 群馬 お取り寄せ",
            "gourmet_name": "もつ煮",
            "michinoeki_name": "道の駅 よしおか温泉・道の駅 霊山たけやま",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🍜 ご当地グルメをお取り寄せ検索",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "♨️ 日帰り温泉 (Onsen)",
            "title": "【秘湯・名湯＆ご当地グルメ】越後湯沢・魚沼エリア温泉＆スキー帰り×へぎそば",
            "comment": "ゲレンデや温泉帰りにツルッと味わう布海苔つなぎのへぎそば。道の駅で土産を眺めつつ、自宅用のお取り寄せもすぐ探せます。",
            "search_keyword": "へぎそば 魚沼 お取り寄せ",
            "gourmet_name": "へぎそば・タレかつ丼",
            "michinoeki_name": "道の駅 南魚沼・道の駅 みつまた",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🍜 ご当地グルメをお取り寄せ検索",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "♨️ 日帰り温泉 (Onsen)",
            "title": "【秘湯・名湯＆ご当地グルメ】会津・裏磐梯エリア日帰り湯×喜多方ラーメン・もつ煮",
            "comment": "雪見風呂やドライブ帰りに嬉しい熱々ご当地グルメ。最寄りの道の駅での休憩ルートとあわせて、お取り寄せ通販もチェックしておきたい逸品。",
            "search_keyword": "喜多方ラーメン お取り寄せ",
            "gourmet_name": "喜多方ラーメン・もつ煮",
            "michinoeki_name": "道の駅 喜多の郷・道の駅 ばんだい",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🍜 ご当地グルメをお取り寄せ検索",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🚗 逆輸入車・SUV",
            "title": "【オーナーズ極秘メモ】冬のスキー＆温泉遠征仕様 ルーフボックス＆4WDスタッドレス",
            "comment": "雪道や山間部の道の駅・温泉ルートで活躍する冬支度ギア。積載量アップのルーフボックスやスタッドレスタイヤ候補をすぐ検索。",
            "search_keyword": "ルーフボックス スキー キャリア SUV",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🚗 逆輸入車・SUV",
            "title": "【オーナーズ極秘メモ】トヨタ セコイア＆USDM フルサイズSUV パーツ探し",
            "comment": "堂々の存在感と積載力。USDMカスタムパーツや補修部品の入手ルート、海外eBay相場と国内流通品をまとめて比較できます。",
            "search_keyword": "トヨタ セコイア パーツ USDM",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🚗 逆輸入車・SUV",
            "title": "【オーナーズ極秘メモ】ランドクルーザー＆ジムニー 車中泊・ラゲッジ収納DIY",
            "comment": "車中泊や温泉・釣り遠征の快適度を左右するラゲッジ整理と電装工夫。定番アイテムから掘り出しパーツまでチェック。",
            "search_keyword": "ジムニー ランクル 車中泊 収納",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🛠️ 燕三条工具 (J-Tools)",
            "title": "【一生モノの逸品】マルト長谷川（KEIBA）・燕三条 精密ニッパー＆ペンチ",
            "comment": "先端の噛み合わせと切れ味に定評がある燕三条の職人ツール。模型・電装・バイク整備から海外DIY層までファンが多い定番です。",
            "search_keyword": "KEIBA 精密ニッパー 燕三条",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🛠️ 燕三条工具 (J-Tools)",
            "title": "【一生モノの逸品】マキタ 18V/40V 電動インパクト＆ブロワ 掘り出しチェック",
            "comment": "DIY・ガレージ作業・洗車後の水滴飛ばしまで大活躍。ジモティーの地元出品や通販の価格比較にすぐ飛べます。",
            "search_keyword": "マキタ 18V インパクト ブロワ",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎣 釣り (Fishing)",
            "title": "【釣果・タックル厳選】ピンテール＆シンキングペンシル 実績ソルトルアー",
            "comment": "飛距離とナチュラルな泳ぎで頼りになる定番ルアー。カラーローテーション用の補充や中古・廃盤カラーの探索にも役立ちます。",
            "search_keyword": "シンキングペンシル ピンテール ルアー",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎣 釣り (Fishing)",
            "title": "【釣果・タックル厳選】ショアジギング メタルジグ＆ライトゲーム ワーム厳選",
            "comment": "堤防・サーフ・漁港で出番が多い定番シルエット。釣行前の補充チェックや海外・国内の掘り出し品チェックにどうぞ。",
            "search_keyword": "メタルジグ ショアジギング ルアー",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎣 釣り (Fishing)",
            "title": "【釣果・タックル厳選】オールドタックル＆スピニングリール メンテ・掘り出し",
            "comment": "時代を超えて愛される名作リールや廃盤プラグ。国内外のコレクター市場（Buyee・eBay）や地元出品（ジモティー）も覗いてみましょう。",
            "search_keyword": "オールドリール ルアー 釣り",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎮 懐ゲー・懐メロ (Retro)",
            "title": "【あの頃の名作アーカイブ】スーパーファミコン 名作RPG・アクション＆互換機",
            "comment": "ドット絵とサウンドの美しさが今なお色褪せないSFC名作群。当時のソフトやHDMI対応互換機の相場をすぐチェックできます。",
            "search_keyword": "スーパーファミコン ソフト 互換機",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎮 懐ゲー・懐メロ (Retro)",
            "title": "【あの頃の名作アーカイブ】ゲームボーイ＆初代プレイステーション 懐かしソフト",
            "comment": "移動中や夜更かしのお供だった名作タイトル。海外でも人気の高い日本製レトロゲームはBuyeeやeBayの比較も面白いです。",
            "search_keyword": "ゲームボーイ プレステ レトロゲーム",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎮 懐ゲー・懐メロ (Retro)",
            "title": "【あの頃の名作アーカイブ】90年代J-POP・ゲームサントラCD＆カセット・レコード",
            "comment": "温泉やドライブの帰り道に流したい懐メロ＆名作サントラ。当時のCD・レコード・関連アイテムをサクッと検索できます。",
            "search_keyword": "90年代 懐メロ ゲーム サントラ CD",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🏍️ カブマニア (Cub)",
            "title": "【カスタム・整備録】リトルカブ / スーパーカブ レストア＆レッグシールド流用",
            "comment": "小径ホイールならではの軽快さとカスタムの自由度。純正・社外パーツや地元での掘り出し車体・部品探しに便利な導線です。",
            "search_keyword": "リトルカブ スーパーカブ パーツ",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🏍️ カブマニア (Cub)",
            "title": "【カスタム・整備録】6V・12V キャブレターOH＆スプロケットセッティングメモ",
            "comment": "加速感や燃費が変わる定番メンテポイント。交換用パッキンやドライブスプロケットなどの関連パーツ検索へすぐ移動できます。",
            "search_keyword": "スーパーカブ キャブレター スプロケット",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
    ]

def load_items():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    for item in data:
                        item["category"] = normalize_category_label(item.get("category"))
                        item.setdefault("search_keyword", "")
                        item.setdefault("gourmet_name", "")
                        item.setdefault("michinoeki_name", "")
                        item.setdefault("source_url", "")
                        item.setdefault("affiliate_url", "")
                        item.setdefault("affiliate_label", "🎯 おじリンゴ特選リンク")
                        item.setdefault("image_path", None)
                        item.setdefault("video_path", None)
                        m_type = item.get("media_type", "ad_fallback")
                        if m_type == "video" and not is_valid_file(item.get("video_path")):
                            item["media_type"] = "ad_fallback"
                        elif m_type == "photo" and not is_valid_file(item.get("image_path")):
                            item["media_type"] = "ad_fallback"
                    return data
        except Exception:
            pass
    defaults = build_default_items()
    save_items(defaults)
    return defaults

def save_items(items):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

def polish_item_text(title, comment, source_url, category, gourmet_name="", michinoeki_name="", destination_name=""):
    style = CATEGORY_STYLES.get(category, {"badge": "【マニア厳選】"})
    badge = style["badge"]
    clean_title = (title or "").strip()
    for v in CATEGORY_STYLES.values():
        clean_title = clean_title.replace(v["badge"], "").strip()
    clean_title = clean_title.replace("【マニア厳選】", "").strip()
    if not clean_title:
        if gourmet_name.strip() and michinoeki_name.strip():
            clean_title = f"{gourmet_name.strip()} × {michinoeki_name.strip()} 旅メモ"
        elif destination_name.strip():
            clean_title = f"{destination_name.strip()} 旅メモ＆立ち寄り記録"
        else:
            clean_title = f"{category} おすすめ情報"
    final_title = f"{badge} {clean_title}"

    parts = []
    if comment.strip():
        parts.append(" ／ ".join([line.strip() for line in comment.strip().splitlines() if line.strip()]))
    if destination_name.strip():
        parts.append(f"📍 行先・エリア: {destination_name.strip()}")
    if gourmet_name.strip():
        parts.append(f"🍜 ご当地グルメ: {gourmet_name.strip()}")
    if michinoeki_name.strip():
        parts.append(f"🚏 狙い目の道の駅・スポット: {michinoeki_name.strip()}")
    if is_valid_url(source_url):
        parts.append("🗺️ 旅メモURL登録済み")
    if not parts:
        parts.append("おじリンゴおすすめの関連ショップ・お取り寄せ・転送サービス入口からチェックできます。")
    return final_title, " ｜ ".join(parts)

def apply_quick_preset(preset):
    st.session_state.category_select = preset["category"]
    st.session_state.title_input = preset["title"]
    st.session_state.last_auto_title = preset["title"]
    if preset.get("destination"):
        st.session_state.destination_select = preset["destination"]
        st.session_state.destination_custom = ""
    else:
        st.session_state.destination_select = "自由入力のみ（全国どこでもOK）"
        st.session_state.destination_custom = ""
    st.session_state.gourmet_input = preset.get("gourmet", "")
    st.session_state.michinoeki_input = preset.get("michinoeki", "")
    st.session_state.comment_input = preset.get("comment", "")
    st.session_state.post_message = ("info", f"「{preset['label']}」をセットしました！選択した地域に合う旅メモ・グルメ・道の駅候補も連動しています。")

def on_title_change():
    current = st.session_state.get("title_input", "").strip()
    if current and current != st.session_state.last_auto_title:
        detected = detect_category_from_title(current)
        if detected:
            st.session_state.category_select = detected
        st.session_state.last_auto_title = current

def handle_post(category_choice, uploaded_photo, uploaded_video):
    title_val = st.session_state.get("title_input", "").strip()
    dest_custom = st.session_state.get("destination_custom", "").strip()
    dest_sel = st.session_state.get("destination_select", "").strip()
    dest_val = dest_custom or (dest_sel if dest_sel != "自由入力のみ（全国どこでもOK）" else "")

    url_val = st.session_state.get("url_input", "").strip()
    gourmet_val = st.session_state.get("gourmet_input", "").strip()
    michinoeki_val = st.session_state.get("michinoeki_input", "").strip()
    aff_url_val = st.session_state.get("affiliate_url_input", "").strip()
    aff_label_val = st.session_state.get("affiliate_label_input", "").strip() or "🎯 おじリンゴ特選リンク"
    comment_val = st.session_state.get("comment_input", "").strip()

    final_cat = normalize_category_label(category_choice)

    if not title_val:
        if gourmet_val and michinoeki_val:
            title_val = f"{gourmet_val} × {michinoeki_val} 立ち寄りメモ"
        elif dest_val:
            title_val = f"{dest_val} 旅メモ＆立ち寄り記録"
        elif gourmet_val:
            title_val = f"{gourmet_val} グルメ＆お取り寄せメモ"
        else:
            title_val = f"{final_cat.split(' ', 1)[-1]} 情報交差点メモ"

    vid_path = save_video_clean(uploaded_video) if uploaded_video is not None else None
    img_path = save_photo_clean(uploaded_photo) if (vid_path is None and uploaded_photo is not None) else None

    if vid_path:
        media_type = "video"
        media_note = "動画つき旅・お宝メモとして登録"
    elif img_path:
        media_type = "photo"
        media_note = "写真つき旅・お宝メモとして登録"
    else:
        media_type = "ad_fallback"
        media_note = "おじリンゴ広告・お取り寄せ入口として登録"

    polished_title, polished_comment = polish_item_text(
        title_val,
        comment_val,
        url_val,
        final_cat,
        gourmet_name=gourmet_val,
        michinoeki_name=michinoeki_val,
        destination_name=dest_val,
    )

    search_kw = gourmet_val or (f"{dest_val} ご当地グルメ" if dest_val else title_val)

    st.session_state.shared_items.insert(
        0,
        {
            "category": final_cat,
            "title": polished_title,
            "comment": polished_comment,
            "search_keyword": search_kw,
            "gourmet_name": gourmet_val,
            "michinoeki_name": michinoeki_val,
            "source_url": url_val if is_valid_url(url_val) else "",
            "affiliate_url": aff_url_val if is_valid_url(aff_url_val) else "",
            "affiliate_label": aff_label_val,
            "image_path": img_path,
            "video_path": vid_path,
            "media_type": media_type,
        },
    )
    save_items(st.session_state.shared_items)

    st.session_state.title_input = ""
    st.session_state.destination_custom = ""
    st.session_state.url_input = ""
    st.session_state.gourmet_input = ""
    st.session_state.michinoeki_input = ""
    st.session_state.affiliate_url_input = ""
    st.session_state.affiliate_label_input = "🎯 おじリンゴ特選リンク"
    st.session_state.comment_input = ""
    st.session_state.last_auto_title = ""
    st.session_state.post_message = ("success", f"「{polished_title}」を【{media_note}】しました！")

if "shared_items" not in st.session_state:
    st.session_state.shared_items = load_items()

if "active_page_view" not in st.session_state:
    st.session_state.active_page_view = "mono"

for k, default_v in [
    ("title_input", ""),
    ("destination_select", "自由入力のみ（全国どこでもOK）"),
    ("destination_custom", ""),
    ("url_input", ""),
    ("gourmet_input", ""),
    ("michinoeki_input", ""),
    ("affiliate_url_input", ""),
    ("affiliate_label_input", "🎯 おじリンゴ特選リンク"),
    ("comment_input", ""),
    ("last_auto_title", ""),
    ("category_select", list(CATEGORY_STYLES.keys())[0]),
    ("post_message", None),
    ("share_bulk_input", ""),
    ("share_target_slot", "自動（空き枠・次の枠）"),
    ("chip_target_slot", "候補①"),
]:
    if k not in st.session_state:
        st.session_state[k] = default_v


os.makedirs(UPLOAD_DIR, exist_ok=True)

st.divider()
global_mode = travel_mode
if "active_season_key" not in st.session_state:
    st.session_state.active_season_key = detect_default_season_key()
active_season_key = st.session_state.active_season_key
active_season = SEASON_PROFILES[active_season_key]
if global_mode == "🇯🇵 国内マニア向け (Japanese)":
    share_heading = "📥 情報交差点：お出かけ便利ナビ＆旅メモ・写真シェア"
    url_placeholder = "旅メモ・立ち寄り先のURL（https://... 地図・温泉・グルメページ等・任意）"
    btn_text = "🔥 「しぇあぷる」に投稿する"
elif global_mode == "🇺🇸 Overseas Fans (English)":
    share_heading = "📥 TRAVEL & SPOT FINDER: PRACTICAL GUIDE & TRIP NOTES"
    url_placeholder = "Travel bookmark / spot URL (https://... optional)"
    btn_text = "🚀 POST to Sharepile"
else:
    share_heading = "📥 SCRAMBLE GUIDE / お出かけ便利ナビ＆旅メモ作成"
    url_placeholder = "旅メモ・共有URL（https://... 任意） / Spot URL (optional)"
    btn_text = "🌍 スクランブル投稿する"

# ==========================================
# 7. 情報交差点・投稿エリア
# ==========================================
st.header(share_heading)

with st.container(border=True):
    st.markdown("**① ワンクリックでテーマを呼び出す（入力ゼロでもすぐセットできます）**")
    p_cols = st.columns(len(QUICK_PRESETS))
    for i, preset in enumerate(QUICK_PRESETS):
        with p_cols[i]:
            st.button(
                preset["label"],
                key=f"preset_btn_{i}",
                use_container_width=True,
                on_click=apply_quick_preset,
                args=(preset,),
            )

    st.divider()

    _cat_keys = list(CATEGORY_STYLES.keys())
    _fishing_cat_key = next(
        (k for k in _cat_keys if ("釣り" in str(k) or "fishing" in str(k).lower())),
        None,
    )

    _fishing_keywords = (
        "釣り", "fishing", "ミノー", "フローティング", "シンキング", "メタルジグ",
        "ジグ", "ルアー", "エギ", "エギング", "アジング", "メバリング", "ワーム",
        "ロッド", "リール", "peライン", "リーダー", "フック", "タチウオ", "シーバス",
        "青物", "根魚", "堤防", "漁港", "海釣り", "船釣り", "釣行", "タックル",
    )

    _prev_auto_title = st.session_state.get("_auto_cat_last_title", "")
    _curr_title_for_cat = st.session_state.get("title_input", "").strip()
    if _curr_title_for_cat != _prev_auto_title:
        st.session_state["_auto_cat_last_title"] = _curr_title_for_cat
        if _fishing_cat_key and any(kw in _curr_title_for_cat.lower() for kw in _fishing_keywords):
            st.session_state["category_select"] = _fishing_cat_key

    c_left, c_right = st.columns([3, 2])
    with c_left:
        title_val = st.text_input(
            "② タイトル・テーマ（プリセットで自動入力／自由入力・空欄でも自動補完）",
            key="title_input",
            on_change=on_title_change,
            placeholder="好きなテーマや地名・お宝名を入力（空欄でも投稿可能）",
        )
    with c_right:
        category_choice = st.selectbox(
            "③ ジャンル（一覧の絞り込み・ボタン表示に連動）",
            _cat_keys,
            key="category_select",
        )

    _title_now_lower = str(st.session_state.get("title_input", title_val or "")).strip().lower()
    _cat_now_str = str(category_choice or "").lower()
    _is_fishing_category = (
        ("釣り" in _cat_now_str or "fishing" in _cat_now_str)
        or any(kw in _title_now_lower for kw in _fishing_keywords)
    )

    is_trip_cat = (
        st.session_state.active_page_view == "travel"
        or CATEGORY_STYLES.get(category_choice, {}).get("is_trip", False)
        or _is_fishing_category
    )

    if is_trip_cat:
        st.markdown(
            "<div class='onsen-trip-badge'>🧭 お出かけ連動ナビ：指定エリアまたはGPS現在住所から、①B級グルメ ②日帰り温泉 ③ガソリンスタンド（営業時間） ④コンビニをすぐ開けます。</div>",
            unsafe_allow_html=True,
        )
        d_col1, d_col2 = st.columns([2, 2])
        with d_col1:
            dest_options = ["自由入力のみ（全国どこでもOK）"] + list(DESTINATION_SUGGESTIONS.keys())
            dest_choice = st.selectbox(
                "📍 全国エリア候補から選ぶ（任意）",
                dest_options,
                key="destination_select",
            )
        with d_col2:
            dest_custom_val = st.text_input(
                "📍 好きな行先・温泉地・市町村を自由入力（GPS押下で現在住所も自動反映）",
                key="destination_custom",
                placeholder="例：燕三条、越後湯沢、白馬、蔵王、ニセコ など（空欄時はGPSで住所取得）",
            )

        active_dest = dest_custom_val.strip() or (dest_choice if dest_choice != "自由入力のみ（全国どこでもOK）" else "")
        suggestions = get_suggestions_for_destination(active_dest)
        current_gourmet_val = st.session_state.get("gourmet_input", "").strip()
        linked_michinoeki_list = get_michinoeki_for_gourmet(current_gourmet_val, suggestions["michinoeki"])

        _guide_sub = (
            f"グルメ「<strong>{current_gourmet_val}</strong>」に連動する道の駅候補を表示中（自由入力もOK）！"
            if current_gourmet_val
            else f"エリア「<strong>{active_dest or '現在地・GPS住所取得モード'}</strong>」の候補を表示中（辞書外の地名・グルメもそのまま検索可能）！"
        )
        st.markdown(
            f"<div class='suggest-guide-box'><strong>🍎 おじリンゴの地域連動サジェスト</strong>：{_guide_sub}</div>",
            unsafe_allow_html=True,
        )

        g_cols = st.columns(len(suggestions["gourmet"]) + 1)
        for gi, g_cand in enumerate(suggestions["gourmet"]):
            with g_cols[gi]:
                if st.button(f"🍜 {g_cand}", key=f"g_cand_{gi}", use_container_width=True):
                    st.session_state.gourmet_input = g_cand
                    matched_m = get_michinoeki_for_gourmet(g_cand, suggestions["michinoeki"])
                    if matched_m and not st.session_state.get("michinoeki_input", "").strip():
                        st.session_state.michinoeki_input = matched_m[0]
                    st.rerun()
        with g_cols[-1]:
            if st.button("✖ グルメ解除", key="g_clear", use_container_width=True):
                st.session_state.gourmet_input = ""
                st.rerun()

        m_cols = st.columns(len(linked_michinoeki_list) + 1)
        for mi, m_cand in enumerate(linked_michinoeki_list):
            with m_cols[mi]:
                if st.button(f"🚏 {m_cand}", key=f"m_cand_{mi}", use_container_width=True):
                    st.session_state.michinoeki_input = m_cand
                    st.rerun()
        with m_cols[-1]:
            if st.button("✖ 道の駅解除", key="m_clear", use_container_width=True):
                st.session_state.michinoeki_input = ""
                st.rerun()

        o_left, o_right = st.columns(2)
        with o_left:
            st.text_input(
                "🍜 ご当地・B級グルメ（候補選択または自由入力・検索＆道の駅連動）",
                key="gourmet_input",
                placeholder="例：へぎそば・タレかつ丼、もつ煮 など",
            )
        with o_right:
            st.text_input(
                "🚏 狙い目の道の駅・立ち寄りスポット（候補選択または自由入力）",
                key="michinoeki_input",
                placeholder="例：道の駅 燕三条地場産センター や任意のスポット名",
            )

        g_now_for_bar = st.session_state.get("gourmet_input", "").strip()
        m_now_for_bar = st.session_state.get("michinoeki_input", "").strip()
        dyn_links = generate_travel_and_spot_links(active_dest, g_now_for_bar, m_now_for_bar, mode_label=global_mode)

        anchor_place = active_dest or m_now_for_bar or ""
        if global_mode == "🇺🇸 Overseas Fans (English)":
            food_base = g_now_for_bar if g_now_for_bar else "local food"
            kw_food = f"{anchor_place} {food_base} within 1km".strip() if anchor_place else f"{food_base} within 1km"
            kw_onsen = f"{anchor_place} day onsen within 1km".strip() if anchor_place else "day onsen within 1km"
            kw_gas = f"{anchor_place} gas station hours within 1km".strip() if anchor_place else "gas station hours within 1km"
            kw_conv = f"{anchor_place} convenience store within 1km".strip() if anchor_place else "convenience store within 1km"

            gps_btn_label = "📍 Get Current Address"
            gps_waiting_txt = "Fetching GPS & resolving current address..."
            gps_unsupported_txt = "Geolocation is not supported. Searching without GPS address."
            gps_error_txt = "Could not get GPS address. Searching with current keyword/radius."
            gps_done_prefix = "Current Address: "
            radius_nearest_label = "🎯 Nearest"
            radius_5_label = "📏 5km"
            radius_10_label = "📏 10km"
            radius_15_label = "📏 15km"
            status_default_txt = (
                f"Area: {anchor_place} / {food_base} (Nearest = 1km)"
                if anchor_place
                else f"Blank Area: Tap '📍 Get Current Address' or search {food_base} (Nearest = 1km)"
            )
            btn_1_food = f"🍜 ① {dyn_links['b_food_label'][:12]}"
            btn_2_onsen = "♨️ ② Day Onsen"
            btn_3_gas = "⛽ ③ Gas (Hours)"
            btn_4_conv = "🏪 ④ Konbini"
        else:
            food_base = g_now_for_bar if g_now_for_bar else "B級グルメ"
            kw_food = f"{anchor_place} {food_base} 半径1km".strip() if anchor_place else f"{food_base} 半径1km"
            kw_onsen = f"{anchor_place} 日帰り温泉 半径1km".strip() if anchor_place else "日帰り温泉 半径1km"
            kw_gas = f"{anchor_place} ガソリンスタンド 営業時間 半径1km".strip() if anchor_place else "ガソリンスタンド 営業時間 半径1km"
            kw_conv = f"{anchor_place} コンビニ 半径1km".strip() if anchor_place else "コンビニ 半径1km"

            gps_btn_label = "📍 現在住所を取得"
            gps_waiting_txt = "GPS取得＆現在住所を逆引き中..."
            gps_unsupported_txt = "GPS非対応ブラウザのため、そのまま検索します。"
            gps_error_txt = "現在住所を取得できませんでした。入力中の条件（最寄り＝半径1km）で検索可能です。"
            gps_done_prefix = "現在住所取得済："
            radius_nearest_label = "🎯 最寄り"
            radius_5_label = "📏 5km"
            radius_10_label = "📏 10km"
            radius_15_label = "📏 15km"
            status_default_txt = (
                f"指定エリア：{anchor_place} ／ {food_base}（最寄り＝半径1km）"
                if anchor_place
                else f"エリア空欄：「📍 現在住所を取得」で住所入力、またはそのまま{food_base}検索（最寄り＝半径1km）"
            )
            btn_1_food = f"🍜 ① {dyn_links['b_food_label'][:10]}"
            btn_2_onsen = "♨️ ② 日帰り温泉"
            btn_3_gas = "⛽ ③ GS（営業時間）"
            btn_4_conv = "🏪 ④ コンビニ"

        def _make_maps_q_url(q_text: str) -> str:
            return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(q_text)}"

        url_1_food = _make_maps_q_url(kw_food)
        url_2_onsen = _make_maps_q_url(kw_onsen)
        url_3_gas = _make_maps_q_url(kw_gas)
        url_4_conv = _make_maps_q_url(kw_conv)

        is_english_flag = "true" if global_mode == "🇺🇸 Overseas Fans (English)" else "false"
        food_base_json = json.dumps(food_base, ensure_ascii=False)
        onsen_base_json = json.dumps("day onsen" if global_mode == "🇺🇸 Overseas Fans (English)" else "日帰り温泉", ensure_ascii=False)
        gas_base_json = json.dumps("gas station hours" if global_mode == "🇺🇸 Overseas Fans (English)" else "ガソリンスタンド 営業時間", ensure_ascii=False)
        conv_base_json = json.dumps("convenience store" if global_mode == "🇺🇸 Overseas Fans (English)" else "コンビニ", ensure_ascii=False)

        st.caption("🧭 4大ダイレクト検索（エリア空欄時は「📍 現在住所を取得」で住所反映 ＋「最寄り[内部1km] / 5km / 10km / 15km」）：")
        _st_components.html(
            f"""
            <div style="font-family: 'Yu Gothic UI', 'Meiryo', sans-serif; font-size: 14px; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 10px; padding: 10px 12px;">
              <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 8px;">
                <button id="gps-btn-unified" type="button" style="padding: 6px 12px; border-radius: 8px; border: 1px solid #0969da; background: #0969da; color: #ffffff; cursor: pointer; font-weight: 600; font-size: 13px;">
                  {gps_btn_label}
                </button>
                <span id="gps-status-unified" style="color: #334155; font-size: 13px; font-weight: 600;">{status_default_txt}</span>
              </div>
              <div style="display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 10px;">
                <button id="rad-btn-nearest" data-rad="1" type="button" style="padding: 5px 11px; border-radius: 999px; border: 1px solid #0f2c59; background: #0f2c59; color: #ffffff; cursor: pointer; font-weight: 700; font-size: 12px;">{radius_nearest_label}</button>
                <button id="rad-btn-5" data-rad="5" type="button" style="padding: 5px 11px; border-radius: 999px; border: 1px solid #475569; background: #ffffff; color: #0f172a; cursor: pointer; font-weight: 700; font-size: 12px;">{radius_5_label}</button>
                <button id="rad-btn-10" data-rad="10" type="button" style="padding: 5px 11px; border-radius: 999px; border: 1px solid #475569; background: #ffffff; color: #0f172a; cursor: pointer; font-weight: 700; font-size: 12px;">{radius_10_label}</button>
                <button id="rad-btn-15" data-rad="15" type="button" style="padding: 5px 11px; border-radius: 999px; border: 1px solid #475569; background: #ffffff; color: #0f172a; cursor: pointer; font-weight: 700; font-size: 12px;">{radius_15_label}</button>
              </div>
              <div style="display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px;">
                <a id="spot-link-food" data-topic={food_base_json} data-kw={json.dumps(kw_food, ensure_ascii=False)} href="{url_1_food}" target="_blank" rel="noopener noreferrer" style="display: flex; align-items: center; justify-content: center; text-align: center; padding: 9px 8px; border-radius: 8px; background: #fff7ed; color: #c2410c; text-decoration: none; font-weight: 700; border: 1px solid #fdba74; font-size: 13px;">{btn_1_food}</a>
                <a id="spot-link-onsen" data-topic={onsen_base_json} data-kw={json.dumps(kw_onsen, ensure_ascii=False)} href="{url_2_onsen}" target="_blank" rel="noopener noreferrer" style="display: flex; align-items: center; justify-content: center; text-align: center; padding: 9px 8px; border-radius: 8px; background: #fff1f2; color: #be123c; text-decoration: none; font-weight: 700; border: 1px solid #fda4af; font-size: 13px;">{btn_2_onsen}</a>
                <a id="spot-link-gas" data-topic={gas_base_json} data-kw={json.dumps(kw_gas, ensure_ascii=False)} href="{url_3_gas}" target="_blank" rel="noopener noreferrer" style="display: flex; align-items: center; justify-content: center; text-align: center; padding: 9px 8px; border-radius: 8px; background: #eef6ff; color: #0969da; text-decoration: none; font-weight: 700; border: 1px solid #b6d7ff; font-size: 13px;">{btn_3_gas}</a>
                <a id="spot-link-conv" data-topic={conv_base_json} data-kw={json.dumps(kw_conv, ensure_ascii=False)} href="{url_4_conv}" target="_blank" rel="noopener noreferrer" style="display: flex; align-items: center; justify-content: center; text-align: center; padding: 9px 8px; border-radius: 8px; background: #effdf4; color: #1a7f37; text-decoration: none; font-weight: 700; border: 1px solid #aceebb; font-size: 13px;">{btn_4_conv}</a>
              </div>
            </div>
            <script>
              const isEnglish = {is_english_flag};
              const initialAnchor = {json.dumps(anchor_place, ensure_ascii=False)};
              const gpsBtnUni = document.getElementById("gps-btn-unified");
              const gpsStatusUni = document.getElementById("gps-status-unified");
              const radButtons = [
                document.getElementById("rad-btn-nearest"),
                document.getElementById("rad-btn-5"),
                document.getElementById("rad-btn-10"),
                document.getElementById("rad-btn-15")
              ];
              const spotLinks = [
                document.getElementById("spot-link-food"),
                document.getElementById("spot-link-onsen"),
                document.getElementById("spot-link-gas"),
                document.getElementById("spot-link-conv")
              ];

              let selectedRadiusKm = "1";
              let resolvedAddress = "";

              const formatRadiusPart = (radKm) => {{
                const km = radKm || "1";
                return isEnglish ? ("within " + km + "km") : ("半径" + km + "km");
              }};

              const getActiveAreaText = () => {{
                if (resolvedAddress) return resolvedAddress;
                try {{
                  const parentDoc = window.parent && window.parent.document;
                  if (parentDoc) {{
                    const inputs = Array.from(parentDoc.querySelectorAll('input[type="text"]'));
                    const destInput = inputs.find((inp) => (inp.getAttribute("aria-label") || "").includes("好きな行先"));
                    if (destInput && destInput.value && destInput.value.trim()) {{
                      return destInput.value.trim();
                    }}
                  }}
                }} catch (e) {{}}
                return initialAnchor;
              }};

              const setParentDestinationInput = (addrText) => {{
                try {{
                  const parentDoc = window.parent && window.parent.document;
                  if (!parentDoc) return;
                  const inputs = Array.from(parentDoc.querySelectorAll('input[type="text"]'));
                  const destInput = inputs.find((inp) => (inp.getAttribute("aria-label") || "").includes("好きな行先"));
                  if (destInput) {{
                    const nativeSetter = Object.getOwnPropertyDescriptor(window.parent.HTMLInputElement.prototype, "value").set;
                    nativeSetter.call(destInput, addrText);
                    destInput.dispatchEvent(new Event("input", {{ bubbles: true }}));
                    destInput.dispatchEvent(new Event("change", {{ bubbles: true }}));
                  }}
                }} catch (e) {{}}
              }};

              const formatJapaneseAddress = (data, lat, lon) => {{
                if (data && data.address) {{
                  const a = data.address;
                  const pref = a.province || a.state || a.region || "";
                  const city = a.city || a.ward || a.town || a.village || a.county || "";
                  const sub = a.suburb || a.quarter || a.neighbourhood || a.road || "";
                  const joined = (pref + city + sub).trim();
                  if (joined) return joined;
                }}
                if (data && data.display_name) {{
                  return data.display_name.split(",").slice(0, 3).join(" ").trim();
                }}
                return lat + "," + lon;
              }};

              const reverseGeocodeAddress = async (lat, lon) => {{
                const url = "https://nominatim.openstreetmap.org/reverse?format=jsonv2&lat=" +
                  encodeURIComponent(lat) + "&lon=" + encodeURIComponent(lon) +
                  "&accept-language=" + (isEnglish ? "en" : "ja");
                const resp = await fetch(url, {{ headers: {{ "Accept": "application/json" }} }});
                if (!resp.ok) throw new Error("Reverse geocode failed");
                const data = await resp.json();
                return formatJapaneseAddress(data, lat, lon);
              }};

              const buildMapsUrlForLink = (el, radKm) => {{
                const topic = el.getAttribute("data-topic") || "";
                const fallbackKw = el.getAttribute("data-kw") || topic;
                const areaText = getActiveAreaText();
                const radPart = formatRadiusPart(radKm);
                const queryStr = areaText
                  ? (areaText + " " + topic + " " + radPart).trim()
                  : (fallbackKw.replace(/半径\d+km|within \d+km/gi, "").trim() + " " + radPart).trim();
                return "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(queryStr);
              }};

              const refreshAllLinks = () => {{
                spotLinks.forEach((el) => {{
                  el.href = buildMapsUrlForLink(el, selectedRadiusKm);
                }});
              }};

              const updateRadiusButtonStyles = () => {{
                radButtons.forEach((btn) => {{
                  const isActive = (btn.getAttribute("data-rad") || "1") === selectedRadiusKm;
                  btn.style.background = isActive ? "#0f2c59" : "#ffffff";
                  btn.style.color = isActive ? "#ffffff" : "#0f172a";
                  btn.style.borderColor = isActive ? "#0f2c59" : "#475569";
                }});
              }};

              radButtons.forEach((btn) => {{
                btn.addEventListener("click", () => {{
                  selectedRadiusKm = btn.getAttribute("data-rad") || "1";
                  updateRadiusButtonStyles();
                  refreshAllLinks();
                }});
              }});

              gpsBtnUni.addEventListener("click", () => {{
                if (!navigator.geolocation) {{
                  gpsStatusUni.textContent = {json.dumps(gps_unsupported_txt, ensure_ascii=False)};
                  refreshAllLinks();
                  return;
                }}
                gpsStatusUni.textContent = {json.dumps(gps_waiting_txt, ensure_ascii=False)};
                navigator.geolocation.getCurrentPosition(
                  async (pos) => {{
                    const lat = pos.coords.latitude.toFixed(6);
                    const lon = pos.coords.longitude.toFixed(6);
                    let addr = lat + "," + lon;
                    try {{
                      addr = await reverseGeocodeAddress(lat, lon);
                    }} catch (e) {{
                      addr = lat + "," + lon;
                    }}
                    resolvedAddress = addr;
                    setParentDestinationInput(addr);
                    refreshAllLinks();
                    gpsStatusUni.textContent = {json.dumps(gps_done_prefix, ensure_ascii=False)} + addr + "（基準：" + formatRadiusPart(selectedRadiusKm) + "）";
                  }},
                  () => {{
                    gpsStatusUni.textContent = {json.dumps(gps_error_txt, ensure_ascii=False)};
                    refreshAllLinks();
                  }},
                  {{ enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }}
                );
              }});

              spotLinks.forEach((el) => {{
                el.addEventListener("click", () => {{
                  el.href = buildMapsUrlForLink(el, selectedRadiusKm);
                }});
              }});

              refreshAllLinks();
            </script>
            """,
            height=145,
        )
    else:
        st.session_state.gourmet_input = ""
        st.session_state.michinoeki_input = ""

    st.markdown("**④ 旅メモ・写真シェア（お出かけのしおりや現地写真・気づきを添えて情報交差点に）**")
    tm1, tm2 = st.columns(2)
    with tm1:
        uploaded_photo = st.file_uploader("📷 旅先・お宝の写真（任意：PNG / JPG / WEBP / GIF）", type=["png", "jpg", "jpeg", "webp", "gif"])
    with tm2:
        uploaded_video = st.file_uploader("🎬 現地動画・クリップ（任意：MP4 / MOV / WEBM）", type=["mp4", "mov", "webm", "m4v"])

    st.text_input(
        "🔗 旅メモ・立ち寄り先URL（旅のしおり用に貼っておけるメモ・任意・空欄OK）",
        key="url_input",
        placeholder=url_placeholder,
    )

    dest_c_memo = st.session_state.get("destination_custom", "").strip()
    dest_s_memo = st.session_state.get("destination_select", "").strip()
    active_dest_memo = dest_c_memo or (dest_s_memo if dest_s_memo != "自由入力のみ（全国どこでもOK）" else "")

    regional_memo_example = get_suggestions_for_destination(active_dest_memo)["sample_memo"]
    memo_caption_prefix = f"💡 地域連動メモ例（{active_dest_memo or '汎用'}）"

    m_lbl_col, m_btn_col = st.columns([3.5, 1.5])
    with m_lbl_col:
        st.caption(f"{memo_caption_prefix}：{regional_memo_example}")
    with m_btn_col:
        if st.button("🍎 この一言例を反映", key="apply_regional_memo_btn", use_container_width=True):
            st.session_state.comment_input = regional_memo_example
            st.rerun()

    st.text_area(
        "📝 旅メモ・立ち寄りメモ・推しポイント（任意・空欄でもOK）",
        key="comment_input",
        placeholder=regional_memo_example,
        height=72,
    )

    dest_c = st.session_state.get("destination_custom", "").strip()
    dest_s = st.session_state.get("destination_select", "").strip()
    active_dest_kw = dest_c or (dest_s if dest_s != "自由入力のみ（全国どこでもOK）" else "")
    gourmet_now = st.session_state.get("gourmet_input", "").strip()
    michinoeki_now = st.session_state.get("michinoeki_input", "").strip()
    comment_now = st.session_state.get("comment_input", "").strip()

    active_jump_kw = (
        gourmet_now
        or title_val.strip()
        or (f"{active_dest_kw} お取り寄せ" if active_dest_kw else "")
    )

    if active_jump_kw:
        jump_label = (
            f"🍜 ご当地グルメ「{active_jump_kw}」のお取り寄せ・関連サイトへクイックジャンプ"
            if gourmet_now
            else f"💡 「{active_jump_kw}」の関連サイトへクイックジャンプ"
        )
        st.info(f"**{jump_label}**")
        q_links = generate_shop_links(active_jump_kw)
        q_labels = get_button_labels(category_choice, global_mode, active_season_key=active_season_key)
        if global_mode == "🇺🇸 Overseas Fans (English)":
            j1, j2, j3, j4 = st.columns(4)
            with j1:
                st.link_button(q_labels["buyee"], q_links["buyee"], use_container_width=True)
            with j2:
                st.link_button(q_labels["ebay"], q_links["ebay"], use_container_width=True)
            with j3:
                st.link_button(q_labels["amazon"], q_links["amazon"], use_container_width=True)
            with j4:
                st.link_button(q_labels["rakuten"], q_links["rakuten"], use_container_width=True)
        else:
            j1, j2, j3, j4, j5 = st.columns(5)
            with j1:
                st.link_button(q_labels["amazon"], q_links["amazon"], use_container_width=True)
            with j2:
                st.link_button(q_labels["rakuten"], q_links["rakuten"], use_container_width=True)
            with j3:
                st.link_button(q_labels["jmty"], q_links["jmty"], use_container_width=True)
            with j4:
                st.link_button(q_labels["buyee"], q_links["buyee"], use_container_width=True)
            with j5:
                st.link_button(q_labels["ebay"], q_links["ebay"], use_container_width=True)

    with st.expander("🔗 推し直リンク＆SNS・動画シェア文メーカー（季節特集に自動連動）", expanded=False):
        a_left, a_right = st.columns([3, 2])
        with a_left:
            st.text_input(
                "関連ショップ・推し直リンクURL（任意）",
                key="affiliate_url_input",
                placeholder="例：https://amzn.to/... や https://hb.afl.rakuten.co.jp/... など",
            )
        with a_right:
            st.text_input(
                "直リンクのボタン名（任意）",
                key="affiliate_label_input",
                placeholder="例：🎯 おじリンゴ特選リンク",
            )
        st.caption(f"📱 選択中の季節「{active_season['label']}」に合わせたSNS紹介文テンプレート（そのままコピーして使えます）：")
        sns_draft = build_sns_share_text(
            title_val=title_val,
            category_choice=category_choice,
            dest_val=active_dest_kw,
            gourmet_val=gourmet_now,
            michinoeki_val=michinoeki_now,
            comment_val=comment_now,
            mode_label=global_mode,
            active_season_key=active_season_key,
        )
        st.code(sns_draft, language="text")

    st.caption("※写真・動画なしでも、気になるアイテムや立ち寄りメモの記録・関連ショップ検索の入口として登録できます。")

    st.button(
        btn_text,
        type="primary",
        on_click=handle_post,
        args=(category_choice, uploaded_photo, uploaded_video),
    )

    if st.session_state.post_message:
        kind, msg = st.session_state.post_message
        if kind == "success":
            st.success(msg)
        elif kind == "warning":
            st.warning(msg)
        elif kind == "info":
            st.info(msg)
        st.session_state.post_message = None










st.divider()
