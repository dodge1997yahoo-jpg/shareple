import base64
from datetime import datetime
import io
import json
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.parse
import uuid

import streamlit as st
from PIL import Image, ImageDraw

# ==========================================
# 1. ページ設定＆収益化・提携リンク一括設定定数
# ==========================================
st.set_page_config(
    page_title="しぇあぷる - Japan Spirit -",
    page_icon="🍎",
    layout="wide",
    initial_sidebar_state="expanded",
)

@st.cache_resource(show_spinner=False)
def _get_compiled_travel_code(script_path_str: str, mtime: float):
    src_text = Path(script_path_str).read_text(encoding="utf-8")
    return compile(src_text, script_path_str, "exec")

if st.session_state.get("current_page") == "travel":
    _travel_script = Path(__file__).resolve().parent / "shareple_travel_page.py"
    if _travel_script.is_file():
        _code_obj = _get_compiled_travel_code(str(_travel_script), _travel_script.stat().st_mtime)
        _travel_ns = {"__name__": "__main__", "__file__": str(_travel_script)}
        exec(_code_obj, _travel_ns)
        st.stop()
    else:
        st.session_state["current_page"] = "shop"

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
PROXY_REQUEST_URL = str(_AFF_CFG.get("PROXY_REQUEST_URL", "") or "")
STAY_AFF_URLS = dict(_AFF_CFG.get("STAY_AFF_URLS") or {})
RAKUTEN_TRAVEL_AFF_URL = (
    str(STAY_AFF_URLS.get("rakuten_travel") or STAY_AFF_URLS.get("default") or "https://travel.rakuten.co.jp/").strip()
)

SUNO_AUDIO_URL = "https://suno.com/s/8qcbiHEkDxuWq3Nt"

DATA_FILE = "shareple_data.json"
BATTLEGROUND_FILE = "shareple_battleground.json"
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
CUTOUT_CACHE_PATH = os.path.join(UPLOAD_DIR, ".ojiringo_circle_cache.png")
CIRCLE_RADIUS_RATIO = 0.485

# ==========================================
# 1-B. 物・冬装備シーズン定義（自動判定＆手動切替）
# ==========================================
SEASON_PROFILES = {
    "winter_gear_fukubukuro": {
        "label": "❄️ 12〜1月：冬装備＆年末初売り福袋",
        "label_en": "❄️ Dec–Jan: Winter Gear & Fukubukuro",
        "months": [12, 1],
        "badge": "❄️ WINTER GEAR & FUKUBUKURO / スタッドレス・防寒・初売り",
        "title_jp": "❄️ 冬装備＆年末予約・初売り福袋（Fukubukuro）厳選チェック",
        "title_en": "❄️ Japan Winter Gear & Year-End / New Year 'Fukubukuro' Guide",
        "desc_jp": "スタッドレスタイヤ・ルーフボックス・防寒ウェア・除雪/作業ギアから、12月予約〜1月初売りの工具・釣り具・アウトドア・懐ゲー福袋まで楽天・Amazon・Yahoo!・Buyee・eBayで比較！",
        "desc_en": "Compare winter tires, roof boxes, cold-weather wear & gear alongside Dec–Jan Fukubukuro lucky bags for J-Tools, lures, camping gear & retro games.",
        "ojiringo_jp": "「冬本番はスタッドレスやルーフボックス・防寒ギアの在庫チェックと、年末予約〜初売り福袋の掘り出し物探しが熱いぞ！3候補ボードで価格や仕様を並べて比べよう！」",
        "ojiringo_en": '"Winter means checking winter tires, roof boxes & cold gear plus Dec–Jan Fukubukuro deals! Line up 3 candidates to compare price, specs & shipping.',
        "hashtag_jp": "#しぇあぷる #冬装備 #スタッドレス #ルーフボックス #防寒ギア #初売り福袋",
        "hashtag_en": "#Sharepile #WinterGear #Fukubukuro #JTools #JapaneseFishing #RetroGames",
    },
    "spring_gear_tackle": {
        "label": "🛠️ 2〜4月：春メンテ＆釣具・パーツ",
        "label_en": "🛠️ Feb–Apr: Spring Tune & Tackle",
        "months": [2, 3, 4],
        "badge": "🔧 SPRING TUNE & TACKLE / Parts & Lures",
        "title_jp": "🔧 春の整備＆ソルト・渓流ルアー・カスタムパーツ探し",
        "title_en": "🔧 Spring Maintenance, JDM Lures & Custom Parts Guide",
        "desc_jp": "シーズンイン前のメンテ用品・カスタムパーツ・実績ルアー＆リールを価格・在庫・海外相場で比較。",
        "desc_en": "Compare maintenance tools, custom parts, and JDM lures & reels across domestic and overseas shops.",
        "ojiringo_jp": "「春先の準備は早めが肝心！工具・パーツ・ルアーの候補を3つ並べて、ポイントや送料までしっかり見比べよう！」",
        "ojiringo_en": '"Early prep pays off! Compare tools, parts & lures side by side before spring season kicks off.',
        "hashtag_jp": "#しぇあぷる #工具 #ルアー #カスタムパーツ #メンテ用品",
        "hashtag_en": "#Sharepile #JDMFishing #JTools #CustomParts",
    },
    "summer_outdoor_craft": {
        "label": "⛺ 5〜7月：アウトドア＆燕三条ギア",
        "label_en": "⛺ May–Jul: Outdoor & Tsubame-Sanjo",
        "months": [5, 6, 7],
        "badge": "⛺ OUTDOOR & CRAFT / CAPTAIN STAG & Tsubame-Sanjo",
        "title_jp": "⛺ キャンプ＆燕三条「キャプテンスタッグ・職人刃物・金物」特集",
        "title_en": "⛺ Outdoor & Craft Gear: CAPTAIN STAG & Tsubame-Sanjo",
        "desc_jp": "三条発『キャプテンスタッグ』や燕三条の鍛造ペグ・焚き火ギア・包丁・職人工具をチェック。",
        "desc_en": "Explore CAPTAIN STAG outdoor gear and Tsubame-Sanjo forged stakes, cookware, knives & tools.",
        "ojiringo_jp": "「アウトドアギアや燕三条の金物は長く使える相棒だ！ふるさと納税や通販・Buyeeで気になる候補を比べてみよう！」",
        "ojiringo_en": '"Camping gear and Tsubame-Sanjo metalcraft are built to last—compare your top picks across shops!',
        "hashtag_jp": "#しぇあぷる #キャプテンスタッグ #燕三条 #キャンプギア #職人工具",
        "hashtag_en": "#Sharepile #CaptainStag #TsubameSanjo #JapanCamping",
    },
    "autumn_gear_archive": {
        "label": "🎮 8〜10月：掘り出しギア＆懐ゲー",
        "label_en": "🎮 Aug–Oct: Archive & Retro Gear",
        "months": [8, 9, 10],
        "badge": "🎮 ARCHIVE & GEAR HUNT / Retro & Specialty Finds",
        "title_jp": "🎮 レトロゲーム・懐メロ・掘り出しギア相場ハンティング",
        "title_en": "🎮 Retro Games, Soundtracks & Specialty Gear Hunting",
        "desc_jp": "SFC・GB・PS1や90年代音源、ニッチな工具・パーツを国内外の相場とあわせてチェック。",
        "desc_en": "Check retro consoles, classic games, soundtracks & specialty gear across domestic and global listings.",
        "ojiringo_jp": "「掘り出しモノはタイミングと相場見比べが命！気になる候補を3枠に入れてじっくり吟味しよう！」",
        "ojiringo_en": '"Great finds take quick comparison—drop up to 3 candidates into the arena and check details!',
        "hashtag_jp": "#しぇあぷる #レトロゲーム #懐ゲー #お宝探し",
        "hashtag_en": "#Sharepile #RetroGames #JapanCollectibles",
    },
    "pre_winter_prep": {
        "label": "⛄ 11月：冬支度・スタッドレス＆防寒",
        "label_en": "⛄ Nov: Pre-Winter Prep & Gear",
        "months": [11],
        "badge": "⛄ PRE-WINTER PREP / Tires, Racks & Cold Gear",
        "title_jp": "⛄ 冬支度スタート！スタッドレス・ルーフボックス・防寒ウェア",
        "title_en": "⛄ Early Winter Prep: Winter Tires, Roof Boxes & Cold Gear",
        "desc_jp": "寒波前の冬タイヤ・キャリア・防寒ウェア・グローブなどの在庫と価格を早めに比較。",
        "desc_en": "Check winter tires, roof carriers, insulated jackets & gloves ahead of peak winter.",
        "ojiringo_jp": "「寒波が来る前に冬装備を固めておこう！タイヤ・キャリア・防寒ウェアの候補を並べて見比べよう！」",
        "ojiringo_en": '"Lock in your winter gear before the deep freeze—compare tires, racks & cold-weather layers!',
        "hashtag_jp": "#しぇあぷる #冬支度 #スタッドレス #防寒ウェア #ルーフボックス",
        "hashtag_en": "#Sharepile #WinterPrep #WinterGear",
    },
}

WINTER_GEAR_CARDS = [
    {
        "id": "wg_tires_rack",
        "tag": "🚗 WINTER CAR GEAR / スタッドレス・ルーフボックス",
        "title_en": "Studless Tires, Snow Chains & Roof Boxes",
        "title_jp": "スタッドレスタイヤ・スノーチェーン・ルーフボックス",
        "desc_en": "Winter tires, cable/rubber chains & roof boxes/carriers for snowy roads and gear hauling.",
        "desc_jp": "雪道走行と積載力アップを支えるスタッドレスタイヤ・チェーン・ルーフボックス・スキー/ギアキャリアの在庫と価格を比較！",
        "deal_note": "🔥 狙い目：適合サイズ・ホイールセット有無・積載容量（L）を3候補で横並び確認",
        "deal_note_en": "🔥 Tip: Compare fitment/size, wheel set options & roof box capacity (L) across 3 slots",
        "query_jp": "スタッドレスタイヤ ルーフボックス スキー キャリア",
        "query_en": "Japan winter car roof box snow gear",
    },
    {
        "id": "wg_cold_wear",
        "tag": "🧥 COLD WEATHER WEAR / 防寒ジャケット・グローブ",
        "title_en": "Insulated Jackets, Thermal Layers & Winter Gloves",
        "title_jp": "防寒ジャケット・サーマルインナー・冬用グローブ",
        "desc_en": "Windproof/water-resistant outer shells, thermal base layers & warm gloves for freezing days.",
        "desc_jp": "屋外作業・釣り・バイク・雪遊びまで使える防寒アウター・電熱/発熱インナー・防水防寒グローブをチェック！",
        "deal_note": "🔥 狙い目：耐水圧/防風仕様・サイズ感・クーポンやポイント還元率を比較",
        "deal_note_en": "🔥 Tip: Compare wind/waterproof specs, sizing & promo coupons/points",
        "query_jp": "防寒着 ジャケット グローブ 防水 冬",
        "query_en": "Japanese winter jacket thermal gloves",
    },
    {
        "id": "wg_fukubukuro_tools",
        "tag": "🎍 NEW YEAR FUKUBUKURO / 年末予約・初売り福袋",
        "title_en": "Dec–Jan Fukubukuro: J-Tools, Lures, Camp & Retro",
        "title_jp": "12〜1月 年末予約＆初売り福袋（工具・釣具・キャンプ・懐ゲー）",
        "desc_en": "Mystery lucky bags for non-battery tools, JDM lures, camping gear & retro games.",
        "desc_jp": "非バッテリー職人工具・釣り具ルアー・キャンプギア・懐ゲーの年末予約＆初売り福袋をチェック！",
        "deal_note": "🔥 狙い目：予約開始時期・中身公開の有無・海外発送時の電池制限（非バッテリー推奨）",
        "deal_note_en": "🔥 Tip: Check pre-order dates, contents hints & non-battery items for easier air shipping",
        "query_jp": "福袋 予約 初売り 工具 釣り具 キャンプ レトロゲーム",
        "query_en": "Japan fukubukuro lucky bag tools fishing retro games",
    },
    {
        "id": "wg_tsubame_suv",
        "tag": "🛠️ TSUBAME-SANJO & SUV / 職人工具・SUVパーツ",
        "title_en": "Tsubame-Sanjo Craft Tools & USDM/SUV Parts",
        "title_jp": "燕三条 職人工具・刃物 ＆ 逆輸入車・SUVパーツ",
        "desc_en": "Precision nippers, knives, camp hardware & SUV/4WD storage or custom parts.",
        "desc_jp": "KEIBAニッパー・燕三条刃物・キャンプ金物と、SUV/4WDのラゲッジ収納・冬支度パーツを国内外で比較！",
        "deal_note": "🔥 狙い目：国内通販在庫とBuyee・eBayの海外相場・送料をまとめてチェック",
        "deal_note_en": "🔥 Tip: Compare domestic stock alongside Buyee & eBay global prices and shipping",
        "query_jp": "燕三条 ニッパー 工具 SUV 車中泊 パーツ",
        "query_en": "Tsubame Sanjo tools SUV 4WD parts Japan",
    },
]

CATEGORY_STYLES = {
    "❄️ 冬装備・防寒・タイヤ": {
        "badge": "【冬支度・装備厳選】",
        "badge_en": "[WINTER GEAR PICK]",
        "label_en": "❄️ Winter Gear & Tires",
        "accent": "#0369a1",
        "keywords": [
            "スタッドレス", "タイヤ", "チェーン", "ルーフボックス", "キャリア",
            "防寒", "ジャケット", "グローブ", "インナー", "冬装備", "除雪", "スノー",
        ],
    },
    "🎍 年末予約・初売り福袋": {
        "badge": "【福袋・初売りハンティング】",
        "badge_en": "[FUKUBUKURO HUNT]",
        "label_en": "🎍 Fukubukuro Lucky Bags",
        "accent": "#b91c1c",
        "keywords": [
            "福袋", "初売り", "福箱", "予約", "ラッキーバッグ", "fukubukuro",
        ],
    },
    "🛠️ 燕三条工具 (J-Tools)": {
        "badge": "【一生モノの逸品】",
        "badge_en": "[J-TOOLS & CRAFT]",
        "label_en": "🛠️ Tsubame-Sanjo J-Tools",
        "accent": "#b45309",
        "keywords": [
            "マキタ", "makita", "電動工具", "工具", "ニッパー", "ペンチ",
            "ドライバー", "レンチ", "インパクト", "ドリル", "ノコギリ",
            "燕三条", "ストックバスターズ", "キャプテンスタッグ", "包丁", "砥石", "ハイコーキ", "bosch", "ボッシュ", "olfa", "silky",
        ],
    },
    "🚗 逆輸入車・SUV": {
        "badge": "【オーナーズ極秘メモ】",
        "badge_en": "[SUV & USDM NOTES]",
        "label_en": "🚗 SUV & USDM Parts",
        "accent": "#1d4ed8",
        "keywords": [
            "suv", "4wd", "逆輸入", "usdm", "セコイア", "sequoia",
            "ランクル", "ランドクルーザー", "ジムニー", "jeep", "ジープ",
            "遠征", "車中泊", "パーツ",
        ],
    },
    "🎣 釣り (Fishing)": {
        "badge": "【釣果・タックル厳選】",
        "badge_en": "[JDM FISHING TACKLE]",
        "label_en": "🎣 JDM Fishing Tackle",
        "accent": "#0f766e",
        "keywords": [
            "ルアー", "ピンテール", "ミノー", "ジグ", "ロッド", "リール",
            "釣り", "フィッシング", "ワーム", "エギ", "フック", "シマノ", "ダイワ",
        ],
    },
    "🎮 懐ゲー・懐メロ (Retro)": {
        "badge": "【あの頃の名作アーカイブ】",
        "badge_en": "[RETRO ARCHIVE]",
        "label_en": "🎮 Retro Games & Music",
        "accent": "#6d28d9",
        "keywords": [
            "ファミコン", "スーファミ", "レトロ", "懐ゲー", "懐メロ",
            "ゲームボーイ", "プレステ", "レコード", "カセット", "アーケード",
        ],
    },
}

QUICK_PRESETS = [
    {
        "label": "❄️ 冬タイヤ＆ルーフボックス",
        "label_en": "❄️ Winter Tires & Roof Box",
        "category": "❄️ 冬装備・防寒・タイヤ",
        "title": "スタッドレスタイヤ・スノーチェーン・ルーフボックス 冬支度比較",
        "keyword": "スタッドレスタイヤ ルーフボックス スキー キャリア",
        "comment": "雪道走行と積載量を確保する冬装備。サイズ適合・ポイント還元・発送スピードを3候補で比較。",
    },
    {
        "label": "🧥 防寒ウェア＆グローブ",
        "label_en": "🧥 Cold Gear & Gloves",
        "category": "❄️ 冬装備・防寒・タイヤ",
        "title": "防寒ジャケット・サーマルインナー・冬用グローブ 厳選",
        "keyword": "防寒着 ジャケット グローブ 防水 冬",
        "comment": "寒さ対策の主力ギア。耐水圧・防風・保温性とサイズ在庫をチェック。",
    },
    {
        "label": "🎍 年末予約＆初売り福袋",
        "label_en": "🎍 New Year Fukubukuro",
        "category": "🎍 年末予約・初売り福袋",
        "title": "12〜1月 年末予約＆初売り福袋（工具・釣具・キャンプ・懐ゲー）",
        "keyword": "福袋 予約 初売り 工具 釣り具 キャンプ レトロゲーム",
        "comment": "オンライン先行予約〜初売りの福箱チェック。海外向けは非バッテリー品・到着日数も確認。",
    },
    {
        "label": "🛠️ 燕三条 工具＆キャプテンスタッグ",
        "label_en": "🛠️ Sanjo Tools & CAPTAIN STAG",
        "category": "🛠️ 燕三条工具 (J-Tools)",
        "title": "燕三条 職人工具・刃物＆キャプテンスタッグ ギア比較",
        "keyword": "キャプテンスタッグ 燕三条 工具 包丁",
        "comment": "KEIBAニッパーや燕三条の刃物・キャンプギアを国内通販＆Buyee・eBayで相場比較。",
    },
    {
        "label": "🚗 SUV・逆輸入車パーツ",
        "label_en": "🚗 SUV & USDM Parts",
        "category": "🚗 逆輸入車・SUV",
        "title": "SUV/4WD・逆輸入車 ラゲッジ収納＆冬支度パーツ",
        "keyword": "ジムニー ランクル セコイア 車中泊 収納 パーツ",
        "comment": "車中泊や冬ギア積載に役立つパーツ・収納アイテムを国内と海外（eBay・Buyee）で比較。",
    },
    {
        "label": "🎮 懐ゲー・懐メロ福箱",
        "label_en": "🎮 Retro Games & Classics",
        "category": "🎮 懐ゲー・懐メロ (Retro)",
        "title": "スーパーファミコン・ゲームボーイ・90年代名作 相場チェック",
        "keyword": "スーパーファミコン ゲームボーイ レトロゲーム",
        "comment": "国内外で人気の高いレトロゲームや懐メロの在庫・相場をワンクリックで比較。",
    },
]


def detect_default_season_key(month_num=None):
    m = month_num if month_num is not None else datetime.now().month
    for s_key, s_val in SEASON_PROFILES.items():
        if m in s_val["months"]:
            return s_key
    return "winter_gear_fukubukuro"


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


def find_ojiringo_path():
    script_dir = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
    user_profile = os.environ.get("USERPROFILE", "")
    onedrive_base = os.environ.get("OneDrive", "")
    home_dir = os.path.expanduser("~")

    search_dirs = []
    for d in [
        script_dir,
        ".",
        UPLOAD_DIR,
        os.path.join(script_dir, "uploads"),
        os.path.join(home_dir, "Desktop", "shareple"),
        os.path.join(user_profile, "Desktop", "shareple") if user_profile else "",
        os.path.join(onedrive_base, "Desktop", "shareple") if onedrive_base else "",
        os.path.join(home_dir, "OneDrive", "Desktop", "shareple"),
        os.path.join(home_dir, "OneDrive - 個人用", "Desktop", "shareple"),
        os.path.join(home_dir, "OneDrive - Personal", "Desktop", "shareple"),
    ]:
        if d and d not in search_dirs:
            search_dirs.append(d)

    exact_candidates = [
        "requirements.jpg", "requirements.jpeg", "requirements.png", "requirements.webp",
        "requirements",
        "ojiringo.jpg", "ojiringo.jpeg", "ojiringo.png", "ojiringo.webp",
        "おじリンゴ.jpg", "おじリンゴ.jpeg", "おじリンゴ.png", "おじリンゴ.webp",
    ]
    for base_d in search_dirs:
        if not os.path.isdir(base_d):
            continue
        for cname in exact_candidates:
            p = os.path.join(base_d, cname)
            if os.path.isfile(p) and os.path.getsize(p) > 200:
                return p
    return None


OJIRINGO_PATH = find_ojiringo_path()


def _detect_image_mime(img_path):
    try:
        with open(img_path, "rb") as f:
            header = f.read(16)
        if header.startswith(bytes.fromhex("ffd8ff")):
            return "image/jpeg"
        if header.startswith(bytes.fromhex("89504e470d0a1a0a")):
            return "image/png"
        if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
            return "image/webp"
        if header.startswith((b"GIF87a", b"GIF89a")):
            return "image/gif"
    except Exception:
        pass
    ext = os.path.splitext(img_path)[1].lower()
    return {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(ext, "image/jpeg")


def _build_circular_transparent_png_bytes(img_path, radius_ratio=CIRCLE_RADIUS_RATIO):
    with Image.open(img_path) as im:
        rgba = im.convert("RGBA")
    w, h = rgba.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    square = rgba.crop((left, top, left + side, top + side))

    scale = 4
    hi_size = side * scale
    mask_hi = Image.new("L", (hi_size, hi_size), 0)
    draw = ImageDraw.Draw(mask_hi)
    cx = hi_size / 2.0
    cy = hi_size / 2.0
    r = hi_size * float(radius_ratio)
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
    mask = mask_hi.resize((side, side), Image.Resampling.LANCZOS)

    out = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    out.paste(square, (0, 0), mask)

    buf = io.BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue()


@st.cache_data(show_spinner=False)
def get_ojiringo_data_uri(img_path):
    if not img_path or not os.path.isfile(img_path):
        return ""
    try:
        png_bytes = _build_circular_transparent_png_bytes(img_path, CIRCLE_RADIUS_RATIO)
        try:
            with open(CUTOUT_CACHE_PATH, "wb") as cf:
                cf.write(png_bytes)
        except Exception:
            pass
        b64 = base64.b64encode(png_bytes).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    except Exception:
        try:
            mime = _detect_image_mime(img_path)
            with open(img_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            return f"data:{mime};base64,{b64}"
        except Exception:
            return ""


OJIRINGO_URI = get_ojiringo_data_uri(OJIRINGO_PATH)

# ==========================================
# 2. スタイル
# ==========================================
st.markdown(
    """
    <style>
    .stApp {
        background-color: #eef2f6;
        color: #0f172a;
        font-family: 'Yu Gothic UI', 'Meiryo', 'Segoe UI', sans-serif;
    }
    [data-testid="stSidebar"] {
        background-color: #e2e8f0;
        border-right: 1px solid #cbd5e1;
    }
    label, .stMarkdown, p, span {
        color: #0f172a;
    }

    .brand-hero {
        background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
        border: 2px solid #1e3a8a;
        border-top: 6px solid #0f2c59;
        border-radius: 18px;
        padding: 24px 22px 20px 22px;
        text-align: center;
        margin-bottom: 16px;
        box-shadow: 0 10px 26px rgba(15, 44, 89, 0.09);
    }
    .brand-top-rule {
        display: inline-flex;
        align-items: center;
        gap: 10px;
        font-size: 1.32rem;
        font-weight: 900;
        letter-spacing: 0.16em;
        color: #0f2c59;
        background: linear-gradient(90deg, #eff6ff 0%, #dbeafe 50%, #eff6ff 100%);
        border: 1.5px solid #93c5fd;
        border-radius: 999px;
        padding: 8px 26px;
        margin-bottom: 14px;
        box-shadow: 0 3px 10px rgba(29, 78, 216, 0.10);
    }
    @media (max-width: 768px) {
        .brand-top-rule {
            font-size: 0.98rem;
            letter-spacing: 0.10em;
            padding: 6px 16px;
        }
    }
    .ojiringo-avatar {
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
    .hero-main-lockup {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-wrap: wrap;
        gap: 10px;
        padding: 12px 26px;
        background: linear-gradient(135deg, #dbeafe 0%, #eff6ff 50%, #dbeafe 100%);
        border-top: 2px solid #0f2c59;
        border-bottom: 2px solid #0f2c59;
        box-shadow: inset 0 1px 0 #ffffff, 0 4px 12px rgba(15, 44, 89, 0.08);
    }
    .hero-brand-name {
        font-size: 3.2rem;
        font-weight: 900;
        letter-spacing: 0.06em;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        -webkit-text-stroke: 2.2px #0f2c59;
        paint-order: stroke fill;
        text-shadow:
            -1.5px -1.5px 0 #0f2c59,
             1.5px -1.5px 0 #0f2c59,
            -1.5px  1.5px 0 #0f2c59,
             1.5px  1.5px 0 #0f2c59,
             0px    3px   6px rgba(15, 44, 89, 0.25);
        line-height: 1.25;
    }
    .hero-spirit-part {
        font-size: 2.0rem;
        font-weight: 800;
        letter-spacing: 0.06em;
        color: #ffffff !important;
        -webkit-text-fill-color: #ffffff !important;
        -webkit-text-stroke: 1.4px #0f2c59;
        paint-order: stroke fill;
        text-shadow:
            -1px -1px 0 #0f2c59,
             1px -1px 0 #0f2c59,
            -1px  1px 0 #0f2c59,
             1px  1px 0 #0f2c59,
             0px   2px  4px rgba(15, 44, 89, 0.20);
        line-height: 1.25;
    }
    .hero-subtitle {
        color: #334155;
        font-size: 0.98rem;
        font-weight: 500;
        margin-top: 12px;
        margin-bottom: 0;
    }

    .scramble-box {
        background: #ffffff;
        border: 1.5px solid #1d4ed8;
        border-left: 6px solid #0f2c59;
        border-radius: 14px;
        padding: 14px 18px;
        margin-bottom: 16px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
    }
    .season-bar-box {
        background: linear-gradient(135deg, #fffbeb 0%, #fff1f2 100%);
        border: 1.5px solid #f59e0b;
        border-left: 6px solid #d97706;
        border-radius: 14px;
        padding: 14px 18px;
        margin-bottom: 16px;
        box-shadow: 0 4px 12px rgba(180, 83, 9, 0.06);
    }
    .ad-banner {
        background: linear-gradient(90deg, #e0ecff 0%, #eff6ff 100%);
        border: 1px solid #93c5fd;
        border-left: 5px solid #1d4ed8;
        border-radius: 12px;
        padding: 14px 18px;
        color: #0f2c59;
        margin-bottom: 18px;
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
        background: linear-gradient(135deg, #eff6ff 0%, #e0f2fe 100%);
        border: 2px solid #0284c7;
        border-left: 7px solid #0369a1;
        border-radius: 16px;
        padding: 18px 20px;
        margin-bottom: 14px;
        box-shadow: 0 8px 20px rgba(2, 132, 199, 0.08);
    }
    .winter-hub-badge {
        display: inline-block;
        background: #0369a1;
        color: #ffffff !important;
        font-size: 0.8rem;
        font-weight: 800;
        padding: 4px 12px;
        border-radius: 999px;
        letter-spacing: 0.06em;
        margin-bottom: 8px;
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
    .gear-card {
        background: #ffffff;
        border: 1.5px solid #bae6fd;
        border-top: 4px solid #0369a1;
        border-radius: 14px;
        padding: 14px 16px;
        margin-bottom: 12px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
    }
    .gear-tag {
        display: inline-block;
        background: #f0f9ff;
        border: 1px solid #7dd3fc;
        color: #0369a1;
        font-size: 0.78rem;
        font-weight: 700;
        padding: 3px 10px;
        border-radius: 999px;
        margin-bottom: 6px;
    }
    .deal-highlight-box {
        background: linear-gradient(90deg, #fffbeb 0%, #fef3c7 100%);
        border: 1px solid #f59e0b;
        border-left: 4px solid #d97706;
        border-radius: 8px;
        padding: 8px 12px;
        margin-top: 8px;
        font-size: 0.84rem;
        font-weight: 700;
        color: #78350f;
    }
    .shipping-faq-box {
        background: #ffffff;
        border: 1.5px solid #f59e0b;
        border-left: 6px solid #b45309;
        border-radius: 14px;
        padding: 14px 18px;
        margin: 8px 0 18px 0;
        box-shadow: 0 4px 12px rgba(180, 83, 9, 0.06);
    }
    .shipping-faq-title {
        font-weight: 800;
        font-size: 0.96rem;
        color: #92400e;
        margin-bottom: 10px;
    }
    .shipping-faq-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 10px;
    }
    .shipping-faq-item {
        background: #fffbeb;
        border: 1px solid #fde68a;
        border-radius: 10px;
        padding: 10px 12px;
        font-size: 0.84rem;
        color: #1e293b;
        line-height: 1.45;
    }
    @media (max-width: 768px) {
        .shipping-faq-grid {
            grid-template-columns: 1fr;
        }
    }
    .proxy-hub-box {
        background: linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%);
        border: 1.5px solid #d97706;
        border-left: 6px solid #b45309;
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 20px;
    }
    .battle-hub-box {
        background: linear-gradient(135deg, #f8fafc 0%, #eef2ff 55%, #eff6ff 100%);
        border: 2px solid #0f2c59;
        border-left: 7px solid #1d4ed8;
        border-radius: 16px;
        padding: 18px 20px;
        margin-bottom: 14px;
        box-shadow: 0 8px 20px rgba(15, 44, 89, 0.08);
    }
    .battle-slot-card {
        background: #ffffff;
        border: 1.5px solid #cbd5e1;
        border-top: 4px solid #1e3a8a;
        border-radius: 14px;
        padding: 14px 15px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
    }
    .battle-slot-winner {
        background: linear-gradient(180deg, #fffbeb 0%, #ffffff 100%);
        border: 2px solid #d97706;
        border-top: 5px solid #b45309;
        border-radius: 14px;
        padding: 14px 15px;
        box-shadow: 0 8px 18px rgba(180, 83, 9, 0.14);
    }
    .battle-winner-badge {
        display: inline-block;
        background: #b45309;
        color: #ffffff !important;
        font-size: 0.78rem;
        font-weight: 800;
        padding: 3px 10px;
        border-radius: 999px;
        margin-bottom: 6px;
    }
    .ojiringo-bubble {
        background: #ffffff;
        border: 1.5px solid #93c5fd;
        border-left: 5px solid #0f2c59;
        border-radius: 12px;
        padding: 12px 14px;
        color: #0f172a;
        font-size: 0.9rem;
        margin-top: 8px;
    }
    .suno-side-box {
        background: #f8fafc;
        border: 1px solid #cbd5e1;
        border-left: 4px solid #0f766e;
        border-radius: 10px;
        padding: 9px 12px;
        margin-top: 8px;
        font-size: 0.82rem;
        color: #334155;
    }
    .ad-entry-box {
        background: #f8fafc;
        border: 1.5px dashed #1d4ed8;
        border-radius: 12px;
        padding: 14px;
        color: #0f172a;
    }
    .ad-entry-title {
        color: #0f2c59;
        font-weight: 700;
        font-size: 0.98rem;
        margin-bottom: 6px;
    }
    .ad-entry-desc {
        color: #334155;
        font-size: 0.86rem;
        margin-bottom: 0;
    }
    .travel-log-badge {
        display: inline-block;
        background: #ecfdf5;
        border: 1px solid #6ee7b7;
        color: #065f46;
        border-radius: 8px;
        padding: 5px 11px;
        font-size: 0.84rem;
        font-weight: 600;
        margin-bottom: 8px;
    }
    .pr-disclosure-note {
        font-size: 0.78rem;
        color: #475569;
        margin-top: 6px;
    }
    .footer-box {
        text-align: center;
        color: #475569;
        font-size: 0.85rem;
        padding: 18px 0 12px 0;
        border-top: 1px solid #cbd5e1;
        margin-top: 28px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# 3. ヘルパー関数
# ==========================================
def render_ojiringo(size=96):
    uri = OJIRINGO_URI
    if uri:
        st.markdown(
            f"<img src='{uri}' class='ojiringo-avatar' style='width:{size}px; height:{size}px;' alt='おじリンゴ' />",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"<div style='width:{size}px; height:{size}px; border-radius:50%; background:#fee2e2; border:2px solid #dc2626; display:flex; align-items:center; justify-content:center; margin:0 auto; font-size:{max(24, int(size*0.45))}px;' aria-label='おじリンゴ'>🍎</div>",
            unsafe_allow_html=True,
        )


def normalize_category_label(cat_text):
    if not cat_text:
        return list(CATEGORY_STYLES.keys())[0]
    if cat_text in CATEGORY_STYLES:
        return cat_text
    for k, v in CATEGORY_STYLES.items():
        if v.get("label_en") == cat_text:
            return k
        base_name = k.split(" ")[1] if " " in k else k
        if base_name in cat_text:
            return k
    return list(CATEGORY_STYLES.keys())[0]


def get_category_display_label(cat_key, mode_label):
    norm_k = normalize_category_label(cat_key)
    en_lbl = CATEGORY_STYLES.get(norm_k, {}).get("label_en", norm_k)
    if mode_label == "🇺🇸 Overseas Fans (English)":
        return en_lbl
    if mode_label == "🌍 SCRAMBLE MODE (国内×海外 融合)":
        return f"{norm_k} / {en_lbl}"
    return norm_k


def detect_category_from_title(title_text):
    if not title_text:
        return None
    lower_t = title_text.lower()
    for cat_name, style in CATEGORY_STYLES.items():
        for kw in style.get("keywords", []):
            if kw.lower() in lower_t:
                return cat_name
    return None


GLOBAL_KEYWORD_DICTIONARY = [
    {
        "jp_query": "スタッドレスタイヤ ルーフボックス スキー キャリア",
        "en_query": "Japan winter car roof box snow gear",
        "chip_label": "❄️ Winter Tire & Rack / 冬装備",
        "chip_en": "❄️ Winter Tire & Rack",
        "triggers": ["tire", "tires", "studless", "roof box", "carrier", "snow", "スタッドレス", "タイヤ", "ルーフボックス", "キャリア"],
    },
    {
        "jp_query": "防寒着 ジャケット グローブ 防水 冬",
        "en_query": "Japanese winter jacket thermal gloves",
        "chip_label": "🧥 Cold Gear / 防寒ウェア",
        "chip_en": "🧥 Cold Gear",
        "triggers": ["jacket", "coat", "gloves", "thermal", "winter wear", "防寒", "ジャケット", "グローブ", "インナー"],
    },
    {
        "jp_query": "燕三条 ニッパー KEIBA",
        "en_query": "Tsubame Sanjo nippers KEIBA",
        "chip_label": "✂️ Nippers / ニッパー",
        "chip_en": "✂️ Nippers (KEIBA)",
        "triggers": ["nipper", "nippers", "cutter", "keiba", "ニッパー", "ペンチ", "燕三条"],
    },
    {
        "jp_query": "燕三条 包丁 菜切 牛刀",
        "en_query": "Tsubame Sanjo Japanese kitchen knife Santoku",
        "chip_label": "🔪 Kitchen Knife / 包丁",
        "chip_en": "🔪 Kitchen Knife",
        "triggers": ["knife", "knives", "santoku", "gyuto", "nakiri", "包丁", "菜切", "牛刀", "刃物"],
    },
    {
        "jp_query": "鍛造ペグ 焚き火 キャンプ 燕三条",
        "en_query": "Japanese forged tent stakes camping gear",
        "chip_label": "⛺ Forged Stakes / 鍛造ペグ",
        "chip_en": "⛺ Forged Stakes",
        "triggers": ["stake", "stakes", "peg", "forged", "camp", "camping", "captain stag", "ペグ", "焚き火", "キャンプ"],
    },
    {
        "jp_query": "ソルトルアー メタルジグ 釣り具",
        "en_query": "JDM fishing lure jig Shimano Daiwa",
        "chip_label": "🎣 JDM Lures / ルアー・釣具",
        "chip_en": "🎣 JDM Lures",
        "triggers": ["lure", "lures", "jig", "fishing", "tackle", "shimano", "daiwa", "ルアー", "ジグ", "釣り"],
    },
    {
        "jp_query": "スーパーファミコン レトロゲーム 福袋",
        "en_query": "Super Famicom retro game Japan",
        "chip_label": "🎮 Retro Games / 懐ゲー",
        "chip_en": "🎮 Retro Games",
        "triggers": ["retro", "famicom", "super famicom", "gameboy", "nintendo", "懐ゲー", "レトロゲーム", "ファミコン", "福袋"],
    },
]


def get_chip_text(gkw_item, mode_label):
    if mode_label == "🇺🇸 Overseas Fans (English)":
        return gkw_item.get("chip_en") or gkw_item["chip_label"].split(" / ")[0]
    return gkw_item["chip_label"]


def expand_bilingual_search_terms(raw_keyword):
    cleaned = (raw_keyword or "").strip()
    lower_q = cleaned.lower()
    matched_jp = []
    matched_en = []

    for entry in GLOBAL_KEYWORD_DICTIONARY:
        if any(trig in lower_q for trig in entry["triggers"]):
            if entry["jp_query"] not in matched_jp:
                matched_jp.append(entry["jp_query"])
            if entry["en_query"] not in matched_en:
                matched_en.append(entry["en_query"])

    has_ascii_words = bool(re.search(r"[a-zA-Z]{2,}", cleaned))
    has_japanese = bool(re.search(r"[ぁ-んァ-ヶ一-龥]", cleaned))

    if matched_jp:
        jp_term = matched_jp[0]
        if has_japanese and cleaned not in jp_term:
            jp_term = f"{cleaned} {jp_term}".strip()
    elif has_ascii_words and not has_japanese:
        if any(w in lower_q for w in ["tool", "tools", "hardware", "craft", "metal", "steel", "pliers", "wrench"]):
            jp_term = f"燕三条 金物 工具 {cleaned}"
        else:
            jp_term = f"{cleaned} 冬装備 日本製"
    else:
        jp_term = cleaned or "スタッドレスタイヤ ルーフボックス 防寒"

    if matched_en:
        en_term = matched_en[0]
        if has_ascii_words and cleaned.lower() not in en_term.lower():
            en_term = f"{cleaned} {en_term}".strip()
    elif has_japanese and not has_ascii_words:
        if any(w in cleaned for w in ["金物", "工具", "ニッパー", "包丁", "のみ", "鉋", "ペグ", "燕三条"]):
            en_term = f"Tsubame Sanjo Japanese tool {cleaned}"
        else:
            en_term = f"Japan winter gear {cleaned}"
    else:
        en_term = cleaned or "Japan winter gear snow tools"

    return {
        "jp_query": jp_term[:80],
        "en_query": en_term[:80],
        "matched": bool(matched_jp or matched_en),
    }


def _wrap_prefix_url(prefix_val, target_url, fallback_query_encoded):
    p = (prefix_val or "").strip()
    if not p:
        return target_url
    if "url=" in p or p.endswith("="):
        return f"{p}{urllib.parse.quote(target_url, safe='')}"
    if p.startswith("http://") or p.startswith("https://"):
        sep = "&" if "?" in p else "?"
        return f"{p}{sep}url={urllib.parse.quote(target_url, safe='')}"
    return f"{p}{fallback_query_encoded}"


def generate_shop_links(query_text, is_en=False, en_query=""):
    q_jp = (query_text or "").strip()
    q_en = (en_query or "").strip() or q_jp
    encoded_jp = urllib.parse.quote(q_jp)
    encoded_global = urllib.parse.quote(q_en if is_en else q_jp)

    tag_part = f"&tag={urllib.parse.quote(AMAZON_TAG.strip())}" if AMAZON_TAG.strip() else ""
    amazon_url = f"https://www.amazon.co.jp/s?k={encoded_jp}{tag_part}"

    raw_rakuten_search = f"https://search.rakuten.co.jp/search/mall/{encoded_jp}/"
    rakuten_url = wrap_rakuten_affiliate(raw_rakuten_search)

    yahoo_url = build_yahoo_shopping_search_url(q_jp)
    jmty_url = f"https://jmty.jp/all/sale?keyword={encoded_jp}"

    raw_buyee = f"https://buyee.jp/item/search/query/{encoded_global}"
    buyee_url = _wrap_prefix_url(BUYEE_AFF_PREFIX, raw_buyee, encoded_global)

    camp_part = f"&campid={urllib.parse.quote(EBAY_CAMPID.strip())}" if EBAY_CAMPID.strip() else ""
    ebay_url = f"https://www.ebay.com/sch/i.html?_nkw={encoded_global}{camp_part}"

    return {
        "amazon": amazon_url,
        "rakuten": rakuten_url,
        "yahoo": yahoo_url,
        "jmty": jmty_url,
        "buyee": buyee_url,
        "ebay": ebay_url,
    }



def get_button_labels(category_label, mode_label, active_season_key="winter_gear_fukubukuro"):
    norm_cat = normalize_category_label(category_label)
    is_fuku_season = active_season_key == "winter_gear_fukubukuro" or norm_cat == "🎍 年末予約・初売り福袋"
    if mode_label == "🇺🇸 Overseas Fans (English)":
        if is_fuku_season:
            return {
                "buyee": "🎍 Buyee Fukubukuro",
                "ebay": "🇺🇸 eBay (Global Price)",
                "amazon": "🛒 Amazon JP Pre-Order",
                "rakuten": "🛍️ Rakuten Lucky Bag",
                "jmty": "🤝 Local Listing (JP)",
            }
        return {
            "buyee": "🌍 Buyee (Bid / Ship)",
            "ebay": "🇺🇸 eBay (Global Price)",
            "amazon": "🛒 Amazon JP (Check)",
            "rakuten": "🛍️ Rakuten (Check)",
            "jmty": "🤝 Local Listing (JP)",
        }
    if mode_label == "🌍 SCRAMBLE MODE (国内×海外 融合)":
        return {
            "amazon": "🛒 Amazon JP / 国内在庫",
            "rakuten": "🛍️ Rakuten / 楽天ポイント",
            "jmty": "🤝 ジモティー / Local JP",
            "buyee": "🌍 Buyee / 海外転送",
            "ebay": "🇺🇸 eBay / 海外相場",
        }
    if is_fuku_season:
        return {
            "amazon": "🎍 Amazon予約・初売り",
            "rakuten": "🛍️ 楽天で福袋予約",
            "jmty": "🤝 ジモティーで地元探し",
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


def build_default_items():
    furusato_tsubame = wrap_rakuten_affiliate(
        "https://search.rakuten.co.jp/search/mall/%E7%87%95%E4%B8%89%E6%9D%A1+%E3%81%B5%E3%82%8B%E3%81%95%E3%81%A8%E7%B4%8D%E7%A8%8E+%E5%B7%A5%E5%85%B7+%E5%8C%85%E4%B8%81/"
    )
    return [
        {
            "category": "❄️ 冬装備・防寒・タイヤ",
            "title": "【冬支度・装備厳選】スタッドレスタイヤ・スノーチェーン・ルーフボックス＆キャリア",
            "title_en": "[WINTER GEAR PICK] Studless Tires, Snow Chains & Roof Boxes",
            "comment": "雪道走行と積載量アップを支える冬装備。サイズ適合・在庫・ポイント還元を楽天・Amazon・Yahoo!で比較。",
            "comment_en": "Winter tires, snow chains & roof boxes for snowy roads and extra cargo space. Compare Rakuten, Amazon & Yahoo! JP.",
            "search_keyword": "スタッドレスタイヤ ルーフボックス スキー キャリア",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "❄️ 冬装備・防寒・タイヤ",
            "title": "【冬支度・装備厳選】防寒ジャケット・サーマルインナー・防水防寒グローブ",
            "title_en": "[WINTER GEAR PICK] Insulated Jackets, Thermal Layers & Winter Gloves",
            "comment": "寒さ対策の主力ギア。屋外作業・冬レジャー・街乗りで使える防寒アウターや手袋をチェック。",
            "comment_en": "Cold-weather shells, thermal base layers & waterproof gloves for winter work, riding & outdoor play.",
            "search_keyword": "防寒着 ジャケット グローブ 防水 冬",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎍 年末予約・初売り福袋",
            "title": "【福袋・初売りハンティング】12〜1月 年末予約＆初売り福袋（工具・釣具・キャンプ・懐ゲー）",
            "title_en": "[FUKUBUKURO HUNT] Dec–Jan Lucky Bags: J-Tools, Lures, Camp & Retro",
            "comment": "オンライン先行予約〜初売りの福箱チェック。海外発送時はリチウム電池制限を避けた非バッテリー品が安心。",
            "comment_en": "Check Dec–Jan Fukubukuro pre-orders and New Year sales. Non-battery items are easiest for overseas air shipping.",
            "search_keyword": "福袋 予約 初売り 工具 釣り具 キャンプ レトロゲーム",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎍 福袋・先行予約会場をチェック",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🛠️ 燕三条工具 (J-Tools)",
            "title": "【一生モノの逸品】燕三条「ストックバスターズ」＆「キャプテンスタッグ」ギア",
            "title_en": "[J-TOOLS & CRAFT] Tsubame-Sanjo Stockbusters & CAPTAIN STAG Gear",
            "comment": "燕三条メーカー約150社が集結するファクトリーアウトレット『ストックバスターズ』と『キャプテンスタッグ』の定番ギア！",
            "comment_en": "Classic outdoor gear from CAPTAIN STAG and factory outlet picks from Tsubame-Sanjo metal & tool makers.",
            "search_keyword": "キャプテンスタッグ 燕三条 工具 包丁",
            "source_url": "https://www.stockbusters.jp/",
            "affiliate_url": furusato_tsubame,
            "affiliate_label": "🎁 燕三条 ふるさと納税（工具・アウトドア）を見る",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🛠️ 燕三条工具 (J-Tools)",
            "title": "【一生モノの逸品】マルト長谷川（KEIBA）・燕三条 精密ニッパー＆ペンチ",
            "title_en": "[J-TOOLS & CRAFT] Maruto Hasegawa (KEIBA) Precision Nippers & Pliers",
            "comment": "先端の噛み合わせと切れ味に定評がある燕三条の職人ツール。電装・模型・整備から海外DIY層まで定番。",
            "comment_en": "Precision nippers and pliers made in Tsubame-Sanjo—trusted for electronics, modeling, mechanics & DIY.",
            "search_keyword": "KEIBA 精密ニッパー 燕三条",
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
            "title_en": "[J-TOOLS & CRAFT] Makita 18V/40V Impact Drivers & Blowers",
            "comment": "DIY・ガレージ・洗車後の水滴飛ばしまで大活躍。ジモティーや各モールの価格・在庫を比較。",
            "comment_en": "Popular for garage, DIY & quick car-wash drying. Compare listings across Japanese shops and local boards.",
            "search_keyword": "マキタ 18V インパクト ブロワ",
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
            "title_en": "[SUV & USDM NOTES] Toyota Sequoia & Full-Size SUV / USDM Parts",
            "comment": "USDMカスタムパーツや補修部品の入手ルート。海外eBay相場と国内流通品をまとめて比較。",
            "comment_en": "Compare USDM custom & replacement parts across eBay global listings and Japanese/import sources.",
            "search_keyword": "トヨタ セコイア パーツ USDM",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🚗 逆輸入車・SUV",
            "title": "【オーナーズ極秘メモ】ランドクルーザー＆ジムニー 冬支度・ラゲッジ収納DIY",
            "title_en": "[SUV & USDM NOTES] Land Cruiser & Jimny Winter Prep & Cargo Storage",
            "comment": "冬ギア積載や車中泊の快適度を左右するラゲッジ整理・収納アイテムをチェック。",
            "comment_en": "Check cargo organizers, winter gear storage & overland/camp accessories for Land Cruiser and Jimny.",
            "search_keyword": "ジムニー ランクル 冬 収納 パーツ",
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
            "title_en": "[JDM FISHING TACKLE] Pintail & Sinking Pencil Saltwater Lures",
            "comment": "飛距離とナチュラルな泳ぎで頼りになる定番ルアー。カラー補充や廃盤探索にも便利。",
            "comment_en": "Long-casting sinking pencils and pintails for saltwater shore/boat fishing—easy restock & color hunt.",
            "search_keyword": "シンキングペンシル ピンテール ルアー",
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
            "title_en": "[JDM FISHING TACKLE] Shore Jigging Metal Jigs & Light Game Lures",
            "comment": "堤防・サーフ・漁港で活躍する定番シルエット。補充チェックや海外・国内の掘り出し探しに。",
            "comment_en": "Versatile metal jigs and light-game tackle for piers, surf & harbors across JP and global shops.",
            "search_keyword": "メタルジグ ショアジギング ルアー",
            "source_url": "",
            "affiliate_url": "",
            "affiliate_label": "🎯 おじリンゴ特選リンク",
            "image_path": None,
            "video_path": None,
            "media_type": "ad_fallback",
        },
        {
            "category": "🎮 懐ゲー・懐メロ (Retro)",
            "title": "【あの頃の名作アーカイブ】スーパーファミコン 名作ソフト＆互換機",
            "title_en": "[RETRO ARCHIVE] Super Famicom Classic Cartridges & Compatibles",
            "comment": "SFC名作ソフトや互換機の相場をチェック。海外ファン向けBuyee・eBay比較もスムーズ。",
            "comment_en": "Check Super Famicom classics and compatible hardware prices across Buyee, eBay & Japan malls.",
            "search_keyword": "スーパーファミコン ソフト 互換機",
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
            "title_en": "[RETRO ARCHIVE] Game Boy & Original PlayStation Retro Titles",
            "comment": "往年の携帯機・据置機タイトルの相場・在庫を国内外で比較できます。",
            "comment_en": "Compare Game Boy and PS1 retro game availability and prices across domestic and overseas listings.",
            "search_keyword": "ゲームボーイ プレステ レトロゲーム",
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
                        item.setdefault("title_en", "")
                        item.setdefault("comment_en", "")
                        item.setdefault("search_keyword", "")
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


# ==========================================
# 3-B. 最終選考（決戦の場）：3候補 軽量比較ボード用ヘルパー
# ==========================================
def parse_shared_payload(raw_text, explicit_url="", explicit_title=""):
    text = (raw_text or "").strip()
    found_urls = re.findall(r"https?://[^\s<>\"\']+", text)
    url_val = (explicit_url or "").strip() or (found_urls[0].rstrip(".,)]）」』") if found_urls else "")
    title_val = (explicit_title or "").strip()

    price_val = ""
    price_patterns = [
        r"[¥￥]\s*[0-9]{1,3}(?:,[0-9]{3})+(?:\s*円)?(?:（税込）|\(税込\)|税込)?",
        r"[¥￥]\s*[0-9]{3,}(?:\s*円)?(?:（税込）|\(税込\)|税込)?",
        r"[0-9]{1,3}(?:,[0-9]{3})+\s*円(?:（税込）|\(税込\)|税込)?",
        r"[0-9]{3,}\s*円(?:（税込）|\(税込\)|税込)?",
    ]
    for pat in price_patterns:
        m_price = re.search(pat, text)
        if m_price:
            raw_p = m_price.group(0).strip()
            digits_only = re.sub(r"[^0-9]", "", raw_p)
            if digits_only:
                formatted_num = f"{int(digits_only):,}"
                suffix = "（税込）" if "税込" in raw_p else ""
                price_val = f"¥{formatted_num}{suffix}"
            else:
                price_val = raw_p
            break

    if not title_val and text:
        rem = text
        for u in found_urls:
            rem = rem.replace(u, " ")
        lines = [ln.strip() for ln in rem.splitlines() if ln.strip()]
        title_val = lines[0] if lines else ""
        if len(title_val) > 80:
            title_val = title_val[:77] + "..."

    domain = ""
    if url_val:
        try:
            domain = (urllib.parse.urlparse(url_val).netloc or "").lower()
        except Exception:
            domain = ""

    site_tag = ""
    if "rakuten" in domain or "楽天" in text:
        site_tag = "楽天"
    elif "amazon" in domain or "amzn" in domain or "amazon" in text.lower():
        site_tag = "Amazon"
    elif "yahoo" in domain or "paypay" in domain or "ヤフー" in text:
        site_tag = "Yahoo!"
    elif "buyee" in domain:
        site_tag = "Buyee"
    elif "ebay" in domain:
        site_tag = "eBay"

    if not title_val and url_val:
        path_parts = [x for x in urllib.parse.urlparse(url_val).path.split("/") if x and not x.isdigit()]
        slug = urllib.parse.unquote(path_parts[-1]) if path_parts else ""
        slug = re.sub(r"[-_]+", " ", slug).strip()
        if slug and not re.fullmatch(r"[0-9a-zA-Z]{1,12}", slug):
            title_val = slug[:50]
        else:
            title_val = f"{site_tag} 候補" if site_tag else "共有候補"

    formatted_name = title_val or (f"{site_tag} 候補" if site_tag else "共有候補")

    note_bits = []
    if any(k in text for k in ["福袋", "初売り", "予約"]):
        note_bits.append("福袋・予約チェック")
    if any(k in text for k in ["スタッドレス", "タイヤ", "ルーフボックス", "防寒"]):
        note_bits.append("冬装備候補")

    return {
        "name": formatted_name[:90],
        "url": url_val,
        "price": price_val,
        "note": "・".join(note_bits),
    }


def build_default_battleground(is_en=False):
    if is_en:
        return {
            "mode": "gear",
            "winner_slot": 0,
            "slots": [
                {
                    "name": "Candidate #1 Winter Gear A (Rakuten)",
                    "url": "",
                    "img_url": "",
                    "price_or_dist": "$85 (approx. \u00a512,800 \u2022 10x Points)",
                    "spec_or_meal": "Waterproof & Insulated \u2022 In Stock",
                    "note": "Best value \u2022 High point reward",
                },
                {
                    "name": "Candidate #2 Winter Gear B (Yahoo!)",
                    "url": "",
                    "img_url": "",
                    "price_or_dist": "$96 (approx. \u00a514,500 \u2022 Coupon Eligible)",
                    "spec_or_meal": "Lightweight \u2022 Warm Lining",
                    "note": "Great design \u2022 Fast dispatch",
                },
                {
                    "name": "Candidate #3 Winter Gear C (Amazon)",
                    "url": "",
                    "img_url": "",
                    "price_or_dist": "$88 (approx. \u00a513,200 \u2022 Next-Day Delivery)",
                    "spec_or_meal": "Wide Size Range \u2022 Quick Ship",
                    "note": "Ideal for urgent winter prep",
                },
            ],
        }
    return {
        "mode": "gear",
        "winner_slot": 0,
        "slots": [
            {
                "name": "\u5019\u88dc\u2460 \u51ac\u88c5\u5099A\uff08\u697d\u5929\uff09",
                "url": "",
                "img_url": "",
                "price_or_dist": "\u00a512,800\uff08\u30dd\u30a4\u30f3\u30c810\u500d\uff09",
                "spec_or_meal": "\u9632\u6c34\u9632\u5bd2\u30fb\u30b5\u30a4\u30ba\u5728\u5eab\u3042\u308a",
                "note": "\u30b3\u30b9\u30d1\u91cd\u8996\u30fb\u9084\u5143\u7387\u9ad8\u3081",
            },
            {
                "name": "\u5019\u88dc\u2461 \u51ac\u88c5\u5099B\uff08Yahoo!\uff09",
                "url": "",
                "img_url": "",
                "price_or_dist": "\u00a514,500\uff08\u30af\u30fc\u30dd\u30f3\u5bfe\u8c61\uff09",
                "spec_or_meal": "\u8efd\u91cf\u30fb\u4fdd\u6e29\u4ed5\u69d8",
                "note": "\u30c7\u30b6\u30a4\u30f3\u597d\u307f\u30fb\u767a\u9001\u65e9\u3081",
            },
            {
                "name": "\u5019\u88dc\u2462 \u51ac\u88c5\u5099C\uff08Amazon\uff09",
                "url": "",
                "img_url": "",
                "price_or_dist": "\u00a513,200\uff08\u7fcc\u65e5\u914d\u9001\uff09",
                "spec_or_meal": "\u30b5\u30a4\u30ba\u5c55\u958b\u8c4a\u5bcc\u30fb\u3059\u3050\u5c4a\u304f",
                "note": "\u6025\u304e\u306e\u51ac\u652f\u5ea6\u306b\u5411\u304d",
            },
        ],
    }


def _is_untouched_sample_slots(slots):
    if not isinstance(slots, list) or len(slots) != 3:
        return False
    names = [str(s.get("name", "")).strip() for s in slots]
    specs = [str(s.get("spec_or_meal", "")).strip() for s in slots]
    known_name_sets = [
        [
            "\u5019\u88dc\u2460 \u30b9\u30ce\u30dc\u30a6\u30a7\u30a2A\uff08\u697d\u5929\uff09",
            "\u5019\u88dc\u2461 \u30b9\u30ce\u30dc\u30a6\u30a7\u30a2B\uff08Yahoo!\uff09",
            "\u5019\u88dc\u2462 \u30b9\u30ce\u30dc\u30a6\u30a7\u30a2C\uff08Amazon\uff09",
        ],
        [
            "\u5019\u88dc\u2460 \u30b9\u30ce\u30dc\u30a6\u30a7\u30a2A (\u697d\u5929)",
            "\u5019\u88dc\u2461 \u30b9\u30ce\u30dc\u30a6\u30a7\u30a2B (Yahoo!)",
            "\u5019\u88dc\u2462 \u30b9\u30ce\u30dc\u30a6\u30a7\u30a2C (Amazon)",
        ],
        [
            "\u5019\u88dc\u2460 \u51ac\u88c5\u5099A\uff08\u697d\u5929\uff09",
            "\u5019\u88dc\u2461 \u51ac\u88c5\u5099B\uff08Yahoo!\uff09",
            "\u5019\u88dc\u2462 \u51ac\u88c5\u5099C\uff08Amazon\uff09",
        ],
        [
            "Candidate #1 Winter Gear A (Rakuten)",
            "Candidate #2 Winter Gear B (Yahoo!)",
            "Candidate #3 Winter Gear C (Amazon)",
        ],
    ]
    known_spec_sets = [
        [
            "\u4e0a\u4e0b\u30bb\u30c3\u30c8\u30fb\u8010\u6c34\u572710,000mm\u30fb\u98df\u4e8b\u306a\u3057",
            "\u30b8\u30e3\u30b1\u30c3\u30c8\u5358\u54c1\u30fb\u8efd\u91cf\u30fb\u98df\u4e8b\u306a\u3057",
            "\u4e0a\u4e0b\u30bb\u30c3\u30c8\u30fb\u30d1\u30b9\u30b1\u30fc\u30b9\u4ed8\u30fb\u98df\u4e8b\u306a\u3057",
        ],
        [
            "\u9632\u6c34\u9632\u5bd2\u30fb\u30b5\u30a4\u30ba\u5728\u5eab\u3042\u308a",
            "\u8efd\u91cf\u30fb\u4fdd\u6e29\u4ed5\u69d8",
            "\u30b5\u30a4\u30ba\u5c55\u958b\u8c4a\u5bcc\u30fb\u3059\u3050\u5c4a\u304f",
        ],
        [
            "Waterproof & Insulated \u2022 In Stock",
            "Lightweight \u2022 Warm Lining",
            "Wide Size Range \u2022 Quick Ship",
        ],
    ]
    return (names in known_name_sets) or (specs in known_spec_sets)



def load_battleground():
    if os.path.exists(BATTLEGROUND_FILE):
        try:
            with open(BATTLEGROUND_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("slots"), list) and len(data["slots"]) == 3:
                    data["mode"] = "gear"
                    data.setdefault("winner_slot", 0)
                    for sl in data["slots"]:
                        sl.setdefault("img_url", "")
                    return data
        except Exception:
            pass
    defaults = build_default_battleground()
    save_battleground(defaults)
    return defaults


def save_battleground(bg_data):
    try:
        with open(BATTLEGROUND_FILE, "w", encoding="utf-8") as f:
            json.dump(bg_data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def polish_item_text(title, comment, source_url, category, keyword_name="", mode_label="🇯🇵 国内マニア向け (Japanese)"):
    style = CATEGORY_STYLES.get(category, {"badge": "【冬装備・お宝厳選】", "badge_en": "[GEAR PICK]"})
    is_en = mode_label == "🇺🇸 Overseas Fans (English)"
    badge = style.get("badge_en", "[GEAR PICK]") if is_en else style["badge"]
    clean_title = (title or "").strip()
    for v in CATEGORY_STYLES.values():
        clean_title = clean_title.replace(v["badge"], "").replace(v.get("badge_en", ""), "").strip()
    clean_title = clean_title.replace("【冬装備・お宝厳選】", "").replace("[GEAR PICK]", "").strip()
    if not clean_title:
        clean_title = keyword_name.strip() or (style.get("label_en", category) if is_en else f"{category} 注目アイテム")
    final_title = f"{badge} {clean_title}"

    parts = []
    if comment.strip():
        parts.append(" / ".join([line.strip() for line in comment.strip().splitlines() if line.strip()]))
    if keyword_name.strip():
        parts.append(f"🔎 Keyword: {keyword_name.strip()}" if is_en else f"🔎 検索キーワード: {keyword_name.strip()}")
    if is_valid_url(source_url):
        parts.append("🔗 Reference URL saved" if is_en else "🔗 参考URL登録済み")
    if not parts:
        parts.append(
            "Check stock, pricing & global listings via the shop buttons below."
            if is_en
            else "各ショップ・海外転送・相場比較ボタンからすぐに在庫や価格を確認できます。"
        )
    return final_title, " ｜ ".join(parts)


# ==========================================
# 4. セッション状態初期化
# ==========================================
if "shared_items" not in st.session_state:
    st.session_state.shared_items = load_items()

if "active_season_key" not in st.session_state:
    st.session_state.active_season_key = detect_default_season_key()

if "battleground" not in st.session_state:
    st.session_state.battleground = load_battleground()


def navigate_to_travel():
    st.session_state["current_page"] = "travel"
    try:
        st.query_params["page"] = "travel"
    except Exception:
        pass
    st.rerun()


for k, default_v in [
    ("title_input", ""),
    ("keyword_input", ""),
    ("url_input", ""),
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


def apply_quick_preset(preset, mode_label="🇯🇵 国内マニア向け (Japanese)"):
    st.session_state.category_select = preset["category"]
    st.session_state.title_input = preset["title"]
    st.session_state.last_auto_title = preset["title"]
    st.session_state.keyword_input = preset.get("keyword", "")
    st.session_state.comment_input = preset.get("comment", "")
    preset_lbl = preset["label_en"] if mode_label == "🇺🇸 Overseas Fans (English)" else preset["label"]
    msg = f"Loaded preset: {preset_lbl}" if mode_label == "🇺🇸 Overseas Fans (English)" else f"「{preset_lbl}」をフォームにセットしました！"
    st.session_state.post_message = ("info", msg)


def on_title_change():
    current = st.session_state.get("title_input", "").strip()
    if current and current != st.session_state.last_auto_title:
        detected = detect_category_from_title(current)
        if detected:
            st.session_state.category_select = detected
        st.session_state.last_auto_title = current


def handle_post(category_choice, uploaded_photo, uploaded_video, mode_label="🇯🇵 国内マニア向け (Japanese)"):
    title_val = st.session_state.get("title_input", "").strip()
    kw_val = st.session_state.get("keyword_input", "").strip()
    url_val = st.session_state.get("url_input", "").strip()
    aff_url_val = st.session_state.get("affiliate_url_input", "").strip()
    aff_label_val = st.session_state.get("affiliate_label_input", "").strip() or "🎯 おじリンゴ特選リンク"
    comment_val = st.session_state.get("comment_input", "").strip()

    is_en = mode_label == "🇺🇸 Overseas Fans (English)"
    final_cat = normalize_category_label(category_choice)
    if not title_val:
        title_val = kw_val or (
            f"{CATEGORY_STYLES.get(final_cat, {}).get('label_en', final_cat)} Pick"
            if is_en
            else f"{final_cat.split(' ', 1)[-1]} 注目アイテム"
        )

    vid_path = save_video_clean(uploaded_video) if uploaded_video is not None else None
    img_path = save_photo_clean(uploaded_photo) if (vid_path is None and uploaded_photo is not None) else None

    if vid_path:
        media_type = "video"
        media_note = "Added as video gear note" if is_en else "動画つき装備・お宝メモとして登録"
    elif img_path:
        media_type = "photo"
        media_note = "Added as photo gear note" if is_en else "写真つき装備・お宝メモとして登録"
    else:
        media_type = "ad_fallback"
        media_note = "Added as shopping comparison card" if is_en else "買い物・相場比較カードとして登録"

    polished_title, polished_comment = polish_item_text(
        title_val,
        comment_val,
        url_val,
        final_cat,
        keyword_name=kw_val,
        mode_label=mode_label,
    )

    search_kw = kw_val or title_val

    st.session_state.shared_items.insert(
        0,
        {
            "category": final_cat,
            "title": polished_title,
            "title_en": polished_title if is_en else "",
            "comment": polished_comment,
            "comment_en": polished_comment if is_en else "",
            "search_keyword": search_kw,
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
    st.session_state.keyword_input = ""
    st.session_state.url_input = ""
    st.session_state.affiliate_url_input = ""
    st.session_state.affiliate_label_input = "🎯 おじリンゴ特選リンク"
    st.session_state.comment_input = ""
    st.session_state.last_auto_title = ""
    st.session_state.post_message = ("success", f"「{polished_title}」→ {media_note}!")


# ==========================================
# 5. ヘッダー＆旅ページ導線＆モード切替＆即検索＆シーズン切替
# ==========================================
st.markdown(
    """
    <div class='brand-hero'>
        <div class='brand-top-rule'>◆ WINTER GEAR &amp; SHOPPING HUB ◆</div>
    """,
    unsafe_allow_html=True,
)
h_left, h_mid, h_right = st.columns([0.5, 4.3, 1.2], vertical_alignment="center")
with h_mid:
    c_icon, c_title = st.columns([1, 5])
    with c_icon:
        render_ojiringo(size=100)
    with c_title:
        st.markdown(
            """
            <div class='hero-main-lockup' translate='no'>
                <span class='hero-brand-name' translate='no'>しぇあぷる</span>
                <span class='hero-spirit-part' translate='no'>- Japan Spirit -</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.markdown("<div class='scramble-box'>", unsafe_allow_html=True)
st.markdown(
    "<h3 style='margin-top:0; color:#0f2c59;'>🚦 SCRAMBLE CROSSING / Shopping &amp; Gear Mode</h3>",
    unsafe_allow_html=True,
)
global_mode = st.radio(
    "SELECT MODE / 訪問モードの選択：",
    [
        "🇯🇵 国内マニア向け (Japanese)",
        "🇺🇸 Overseas Fans (English)",
        "🌍 SCRAMBLE MODE (国内×海外 融合)",
    ],
    horizontal=True,
)
st.markdown("</div>", unsafe_allow_html=True)

def _sync_battleground_widget_keys(bg_obj):
    for idx_w, sl_w in enumerate(bg_obj.get("slots", [])):
        st.session_state[f"bg_name_gear_{idx_w}"] = sl_w.get("name", "")
        st.session_state[f"bg_url_gear_{idx_w}"] = sl_w.get("url", "")
        st.session_state[f"bg_img_gear_{idx_w}"] = sl_w.get("img_url", "")
        st.session_state[f"bg_a1_gear_{idx_w}"] = sl_w.get("price_or_dist", "")
        st.session_state[f"bg_a2_gear_{idx_w}"] = sl_w.get("spec_or_meal", "")
        st.session_state[f"bg_note_gear_{idx_w}"] = sl_w.get("note", "")


is_en_global = global_mode == "🇺🇸 Overseas Fans (English)"
if _is_untouched_sample_slots(st.session_state.battleground.get('slots', [])):
    _target_sample = build_default_battleground(is_en=is_en_global)
    if [(s.get('name'), s.get('price_or_dist'), s.get('spec_or_meal'), s.get('note')) for s in st.session_state.battleground['slots']] != [(s.get('name'), s.get('price_or_dist'), s.get('spec_or_meal'), s.get('note')) for s in _target_sample['slots']]:
        st.session_state.battleground['slots'] = _target_sample['slots']
        st.session_state["bg_sample_rev"] = st.session_state.get("bg_sample_rev", 0) + 1
        save_battleground(st.session_state.battleground)
        _sync_battleground_widget_keys(st.session_state.battleground)
is_scramble_global = global_mode == "🌍 SCRAMBLE MODE (国内×海外 融合)"

with h_right:
    st.button(
        "🍑 Travel Mode" if is_en_global else ("🍑 旅に出るっ！ / Travel" if is_scramble_global else "🍑 旅に出るっ！"),
        key="header_side_travel_btn",
        type="primary",
        use_container_width=True,
        on_click=navigate_to_travel,
    )

hero_sub_text = (
    "~ Compare Japan Winter Gear, Cold Wear, Fukubukuro Lucky Bags & Global Shops Across 3 Picks ~"
    if is_en_global
    else (
        "〜 冬装備・スタッドレス＆防寒ギア・年末初売り福袋と国内外ショップを3候補でサクッと比較 / Winter Gear & Global Shop Comparison 〜"
        if is_scramble_global
        else "〜 冬装備・スタッドレス＆防寒ギア・年末初売り福袋と国内外ショップを3候補でサクッと比較 〜"
    )
)
st.markdown(
    f"""
        <p class='hero-subtitle'>{hero_sub_text}</p>
    </div>
    """,
    unsafe_allow_html=True,
)

bg_state = st.session_state.battleground
bg_mode = "gear"
bg_winner = int(bg_state.get("winner_slot", 0) or 0)


quick_search_heading = (
    "🔎 Instant Search: Winter Gear, Fukubukuro &amp; Shops (Rakuten · Amazon · Yahoo! · eBay · Buyee)"
    if is_en_global
    else (
        "🔎 冬装備＆欲しい物を即検索 / Instant Search (楽天・Amazon・Yahoo!・eBay・Buyee)"
        if is_scramble_global
        else "🔎 冬装備＆欲しい物を即検索（楽天・Amazon・Yahoo!・eBay・Buyee）"
    )
)
quick_search_sub = (
    "Type or tap a gear chip below—auto-expanded for Japanese malls &amp; overseas comparison."
    if is_en_global
    else "Type or tap a gear chip below—auto-expanded for Japanese malls &amp; overseas comparison."
)

st.markdown("<div class='battle-hub-box' translate='no'>", unsafe_allow_html=True)
st.markdown(
    f"""
    <div style='font-weight:900; font-size:1.05rem; color:#991b1b; margin-bottom:4px;'>
        {quick_search_heading}
    </div>
    <p style='margin:0 0 8px 0; font-size:0.88rem; color:#0f172a; font-weight:700;'>
        {quick_search_sub}
    </p>
    """,
    unsafe_allow_html=True,
)

slot_opt_auto = "Auto (Next/Empty)" if is_en_global else "自動（空き枠・次の枠）"
slot_opt_1 = "Slot #1" if is_en_global else "候補①"
slot_opt_2 = "Slot #2" if is_en_global else "候補②"
slot_opt_3 = "Slot #3" if is_en_global else "候補③"

sc_in, sc_slot, sc_btn = st.columns([4.2, 1.8, 1.5])
with sc_in:
    st.text_input(
        "Paste URL, title, or gear keyword (winter tire, jacket, J-tools, URL)"
        if is_en_global
        else "Paste URL, title, or gear keyword (スタッドレス・防寒ウェア・型番・URLなどを入力)",
        key="share_bulk_input",
        placeholder="e.g. winter jacket / roof box / KEIBA nippers / https://..."
        if is_en_global
        else "e.g. スタッドレスタイヤ / ルーフボックス / 防寒ジャケット / 26,990円 https://...",
    )
with sc_slot:
    st.selectbox(
        "Target Slot" if is_en_global else "投入先",
        [slot_opt_auto, slot_opt_1, slot_opt_2, slot_opt_3],
        key="share_target_slot",
    )
with sc_btn:
    st.write("")
    if st.button(
        "⚡ Add to Arena" if is_en_global else "⚡ 決戦に自動投入",
        key="bg_auto_import_btn",
        type="primary",
        use_container_width=True,
    ):
        raw_bulk = st.session_state.get("share_bulk_input", "").strip()
        if not raw_bulk:
            st.toast("Paste a keyword, title, or URL first!" if is_en_global else "先に左側の入力欄へ商品名やURLを貼り付けてください！")
        else:
            parsed = parse_shared_payload(raw_bulk)
            slot_choice = st.session_state.get("share_target_slot", slot_opt_auto)
            if slot_choice in [slot_opt_1, "候補①"]:
                t_idx = 0
            elif slot_choice in [slot_opt_2, "候補②"]:
                t_idx = 1
            elif slot_choice in [slot_opt_3, "候補③"]:
                t_idx = 2
            else:
                t_idx = next(
                    (
                        i
                        for i, sl in enumerate(st.session_state.battleground["slots"])
                        if not (sl.get("url") or "").strip()
                        and (not (sl.get("name") or "").strip() or (sl.get("name") or "").strip() in ["候補①", "候補②", "候補③"])
                    ),
                    None,
                )
                if t_idx is None:
                    t_idx = next(
                        (
                            i
                            for i, sl in enumerate(st.session_state.battleground["slots"])
                            if not (sl.get("url") or "").strip()
                        ),
                        0,
                    )
            cur_sl = st.session_state.battleground["slots"][t_idx]
            is_sample_slot = (cur_sl.get("name") or "").strip().startswith("候補") and not (cur_sl.get("url") or "").strip()
            cur_sl["name"] = parsed["name"]
            cur_sl["url"] = parsed["url"]
            if parsed.get("price"):
                cur_sl["price_or_dist"] = parsed["price"]
            elif is_sample_slot:
                cur_sl["price_or_dist"] = ""
            if is_sample_slot:
                cur_sl["spec_or_meal"] = ""
            cur_sl["note"] = parsed["note"] if parsed["note"] else ""
            _sync_battleground_widget_keys(st.session_state.battleground)
            save_battleground(st.session_state.battleground)
            st.rerun()

gkw_cols = st.columns(len(GLOBAL_KEYWORD_DICTIONARY))
for gkw_i, gkw_item in enumerate(GLOBAL_KEYWORD_DICTIONARY):
    with gkw_cols[gkw_i]:
        if st.button(get_chip_text(gkw_item, global_mode), key=f"global_kw_chip_{gkw_i}", use_container_width=True):
            chosen_kw = gkw_item["en_query"] if is_en_global else gkw_item["jp_query"]
            st.session_state.share_bulk_input = chosen_kw
            target_c_idx = next(
                (
                    i
                    for i, sl in enumerate(st.session_state.battleground["slots"])
                    if not (sl.get("url") or "").strip()
                    and (not (sl.get("name") or "").strip() or (sl.get("name") or "").strip() in ["候補①", "候補②", "候補③"])
                ),
                0,
            )
            st.session_state.battleground["slots"][target_c_idx]["name"] = get_chip_text(gkw_item, global_mode)
            st.session_state.battleground["slots"][target_c_idx]["note"] = (
                f"Search set: {gkw_item['en_query']}\" if is_en_global else f\"検索セット: {gkw_item['jp_query']}"
            )
            _sync_battleground_widget_keys(st.session_state.battleground)
            save_battleground(st.session_state.battleground)
            st.rerun()

bulk_kw_raw = st.session_state.get("share_bulk_input", "").strip()
bulk_kw_clean = re.sub(r"https?://\S+", "", bulk_kw_raw).strip()
if not bulk_kw_clean:
    first_slot_name = (st.session_state.battleground["slots"][0].get("name") or "").strip()
    candidate_kw = re.sub(r"^候補[①②③]\s*", "", first_slot_name).split("（")[0].strip()
    candidate_kw = re.sub(r"^(?:楽天|Amazon|Yahoo!|ヤフー)\s+[a-zA-Z0-9_-]+\s*", "", candidate_kw, flags=re.IGNORECASE).strip()
    if candidate_kw.lower() in ["oc sports", "楽天", "amazon", "yahoo!", "共有候補", "候補"]:
        candidate_kw = ""
    bulk_kw_clean = "Japan winter gear snow tools" if is_en_global else (candidate_kw or "スタッドレスタイヤ 防寒")

bilingual_terms = expand_bilingual_search_terms(bulk_kw_clean)
jp_search_kw = bilingual_terms["jp_query"]
en_search_kw = bilingual_terms["en_query"]

bulk_shop_links_jp = generate_shop_links(jp_search_kw)
bulk_shop_links_en = generate_shop_links(en_search_kw)
kw_short_jp = jp_search_kw[:16]
kw_short_en = en_search_kw[:22]

if bilingual_terms["matched"] or re.search(r"[a-zA-Z]{2,}", bulk_kw_clean):
    cap_txt = (
        f"? Query expansion: JP Malls ? \"{jp_search_kw}\" ? Overseas ? \"{en_search_kw}\""
        if is_en_global
        else f"✨ 検索補完：国内モール → 「{jp_search_kw}」 ｜ 海外相場 → 「{en_search_kw}」"
    )
    st.caption(cap_txt)

dom_c1, dom_c2, dom_c3 = st.columns(3)
with dom_c1:
    rak_lbl = (
        f"??? Rakuten JP: \"{kw_short_jp}\" (PR)"
        if is_en_global
        else (f"🛍️ 楽天 / Rakuten「{kw_short_jp}」（PR）" if is_scramble_global else f"🛍️ 楽天で「{kw_short_jp}」を探す（PR）")
    )
    st.link_button(rak_lbl, bulk_shop_links_jp["rakuten"], type="primary", use_container_width=True)
with dom_c2:
    amz_lbl = (
        f"?? Amazon JP: \"{kw_short_jp}\" (PR)"
        if is_en_global
        else (f"🛒 Amazon JP「{kw_short_jp}」（PR）" if is_scramble_global else f"🛒 Amazonで「{kw_short_jp}」を探す（PR）")
    )
    st.link_button(amz_lbl, bulk_shop_links_jp["amazon"], use_container_width=True)
with dom_c3:
    yah_lbl = (
        f"🛍️ Yahoo! JP: \"{kw_short_jp}\" (PR)"
        if is_en_global
        else (f"🛍️ Yahoo! JP「{kw_short_jp}」（PR）" if is_scramble_global else f"🛍️ Yahoo!で「{kw_short_jp}」を探す（PR）")
    )
    st.link_button(yah_lbl, bulk_shop_links_jp["yahoo"], use_container_width=True)

glb_c1, glb_c2 = st.columns(2)
with glb_c1:
    ebay_lbl = (
        f"🇺🇸 eBay Global: \"{kw_short_en}\" (PR)"
        if is_en_global
        else (f"🇺🇸 eBay「{kw_short_en}」（PR）" if is_scramble_global else f"🇺🇸 eBayで「{kw_short_en}」を探す（PR）")
    )
    st.link_button(ebay_lbl, bulk_shop_links_en["ebay"], use_container_width=True)
with glb_c2:
    buy_lbl = (
        f"🌍 Buyee Proxy: \"{kw_short_en}\" (PR)"
        if is_en_global
        else (f"🌍 Buyee「{kw_short_en}」（PR）" if is_scramble_global else f"🌍 Buyeeで「{kw_short_en}」を探す（PR）")
    )
    st.link_button(buy_lbl, bulk_shop_links_en["buyee"], use_container_width=True)
st.markdown("</div>", unsafe_allow_html=True)

season_bar_title = (
    "🗓️ SEASONAL GEAR CYCLE / Switch Season &amp; Gear Focus"
    if is_en_global
    else "🗓️ SEASONAL GEAR CYCLE / 季節の買い物＆装備切替"
)
st.markdown("<div class='season-bar-box'>", unsafe_allow_html=True)
st.markdown(f"<div style='font-weight:800; color:#92400e; margin-bottom:8px;'>{season_bar_title}</div>", unsafe_allow_html=True)
s_keys = list(SEASON_PROFILES.keys())
s_cols = st.columns(len(s_keys))
for idx_s, sk in enumerate(s_keys):
    s_prof = SEASON_PROFILES[sk]
    is_active_s = st.session_state.active_season_key == sk
    s_btn_lbl = s_prof.get("label_en", s_prof["label"]) if is_en_global else s_prof["label"]
    with s_cols[idx_s]:
        if st.button(
            s_btn_lbl,
            key=f"season_btn_{sk}",
            type="primary" if is_active_s else "secondary",
            use_container_width=True,
        ):
            st.session_state.active_season_key = sk
            st.rerun()
st.markdown("</div>", unsafe_allow_html=True)

active_season_key = st.session_state.active_season_key
if active_season_key not in SEASON_PROFILES:
    active_season_key = next(iter(SEASON_PROFILES.keys()))
    st.session_state.active_season_key = active_season_key
if active_season_key not in SEASON_PROFILES:
    active_season_key = next(iter(SEASON_PROFILES.keys()))
    st.session_state.active_season_key = active_season_key
active_season = SEASON_PROFILES[active_season_key]
active_season_label_disp = active_season.get("label_en", active_season["label"]) if is_en_global else active_season["label"]

if is_en_global:
    ojiringo_talk = active_season["ojiringo_en"]
elif is_scramble_global:
    ojiringo_talk = f"{active_season['ojiringo_jp']} / {active_season['ojiringo_en']}"
else:
    ojiringo_talk = active_season["ojiringo_jp"]

with st.sidebar:
    render_ojiringo(size=76)
    side_char_badge = "🍎 Ojiringo (Gear &amp; Shopping)" if is_en_global else "🍎 おじリンゴ（買い物メモ）"
    st.markdown(
        f"""
        <div style='text-align:center; margin-top:2px; margin-bottom:4px;'>
            <span style='display:inline-block; background:#eff6ff; color:#0f2c59; border:1px solid #93c5fd; font-weight:800; font-size:0.82rem; padding:2px 10px; border-radius:999px;'>
                {side_char_badge}
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("<span translate='no'><strong>しぇあぷる - Japan Spirit -</strong></span>", unsafe_allow_html=True)
    st.button(
        "🍑 Go to Travel Page" if is_en_global else "🍑 旅に出るっ！",
        key="side_nav_travel_btn",
        type="primary",
        use_container_width=True,
        on_click=navigate_to_travel,
    )
    st.markdown(f"<div class='ojiringo-bubble'>{ojiringo_talk}</div>", unsafe_allow_html=True)
    suno_title = "🎵 Ojiringo Bonus Track (Suno)" if is_en_global else "🎵 おじリンゴの寄り道サウンド（Suno）"
    suno_sub = "Bonus character audio in the sidebar." if is_en_global else "サイド枠のオマケ音源です。"
    suno_btn = "🎵 Listen on Suno" if is_en_global else "🎵 Sunoでキャラ音源を聴く"
    st.markdown(
        f"""
        <div class='suno-side-box'>
            <strong>{suno_title}</strong><br>
            <span style='font-size:0.78rem; color:#475569;'>{suno_sub}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.link_button(suno_btn, SUNO_AUDIO_URL, use_container_width=True)
    st.divider()
    st.write(f"**{'Current Mode' if is_en_global else '現在モード'}:**\n{global_mode}")
    st.write(f"**{'Season Focus' if is_en_global else '表示中のシーズン'}:**\n{active_season_label_disp}")

if is_en_global:
    banner_html = (
        f"<div class='ad-banner'>"
        f"<strong>🍎 Gear &amp; Shopping Notes ({active_season_label_disp}):</strong> {active_season['desc_en']}<br>"
        f"<span style='font-size:0.84rem; color:#1e3a8a;'>※Looking for Japan trips, stays &amp; routes? Check the \"🍑 Go to Travel Page\" view. Here you can focus on gear &amp; shopping comparison. (Includes PR / affiliate links)</span>"
        f"</div>"
    )
elif is_scramble_global:
    banner_html = (
        f"<div class='ad-banner'>"
        f"<strong>🍎 冬装備＆買い物メモ / Gear Notes ({active_season['label']}):</strong> {active_season['desc_jp']} / {active_season['desc_en']}<br>"
        f"<span style='font-size:0.84rem; color:#1e3a8a;'>※旅・宿・ルート案内は「🍑 旅に出るっ！」ページへ集約済み。ここでは冬装備＆お宝の比較・検索に集中できます。（PR導線含む）</span>"
        f"</div>"
    )
else:
    banner_html = (
        f"<div class='ad-banner'>"
        f"<strong>🍎 冬装備＆買い物メモ（{active_season['label']}）：</strong> {active_season['desc_jp']}<br>"
        f"<span style='font-size:0.84rem; color:#1e3a8a;'>※旅・宿・ルート案内は「🍑 旅に出るっ！」ページへ集約済み。ここでは冬装備＆お宝の比較・検索に集中できます。（PR導線含む）</span>"
        f"</div>"
    )
st.markdown(banner_html, unsafe_allow_html=True)

# ==========================================
# 6. ① 欲しい物3候補比較ボード（Decision Arena）
# ==========================================
st.header("🛍️ ① 3-Pick Gear &amp; Shopping Comparison Board" if is_en_global else "🛍️ ① 冬装備＆欲しい物 3候補比較ボード")

qp_url = st.query_params.get("share_url", "") or st.query_params.get("url", "")
qp_title = st.query_params.get("share_title", "") or st.query_params.get("title", "")
qp_text = st.query_params.get("share_text", "") or st.query_params.get("text", "")
qp_key = f"{qp_url}|{qp_title}|{qp_text}"

if (qp_url or qp_title or qp_text) and st.session_state.get("_last_qp_share") != qp_key:
    st.session_state["_last_qp_share"] = qp_key
    parsed_qp = parse_shared_payload(qp_text or qp_title, explicit_url=qp_url, explicit_title=qp_title)
    target_qp_idx = next(
        (i for i, sl in enumerate(st.session_state.battleground["slots"]) if not (sl.get("url") or "").strip() and (sl.get("name") or "").strip().startswith("候補")),
        0,
    )
    cur_qp_slot = st.session_state.battleground["slots"][target_qp_idx]
    is_sample_qp = (cur_qp_slot.get("name") or "").strip().startswith("候補") and not (cur_qp_slot.get("url") or "").strip()
    cur_qp_slot["name"] = parsed_qp["name"]
    cur_qp_slot["url"] = parsed_qp["url"]
    if parsed_qp.get("price"):
        cur_qp_slot["price_or_dist"] = parsed_qp["price"]
    elif is_sample_qp:
        cur_qp_slot["price_or_dist"] = ""
    if is_sample_qp:
        cur_qp_slot["spec_or_meal"] = ""
    cur_qp_slot["note"] = parsed_qp["note"] if parsed_qp["note"] else ("" if is_sample_qp else cur_qp_slot.get("note", ""))
    _sync_battleground_widget_keys(st.session_state.battleground)
    save_battleground(st.session_state.battleground)
    st.toast(f"Loaded \"{parsed_qp['name']}\" into Slot #{target_qp_idx + 1}!" if is_en_global else f"共有データから「{parsed_qp['name']}」を候補{target_qp_idx + 1}にセットしました！")

bm1, bm2 = st.columns([2.5, 2.5])
with bm1:
    if st.button("🧹 Clear All Slots" if is_en_global else "🧹 全枠クリア", key="bg_clear_all", use_container_width=True):
        st.session_state.battleground = {
            "mode": "gear",
            "winner_slot": 0,
            "slots": [
                {"name": "候補①", "url": "", "img_url": "", "price_or_dist": "", "spec_or_meal": "", "note": ""},
                {"name": "候補②", "url": "", "img_url": "", "price_or_dist": "", "spec_or_meal": "", "note": ""},
                {"name": "候補③", "url": "", "img_url": "", "price_or_dist": "", "spec_or_meal": "", "note": ""},
            ],
        }
        _sync_battleground_widget_keys(st.session_state.battleground)
        save_battleground(st.session_state.battleground)
        st.rerun()
with bm2:
    if st.button("💾 Save Comparison" if is_en_global else "💾 比較内容を保存", key="bg_save_btn", type="primary", use_container_width=True):
        save_battleground(st.session_state.battleground)
        st.toast("Comparison board saved!" if is_en_global else "比較ボードの内容を保存しました！")

chip_presets = [
    ("ポイント10倍", "10x Points", "price_or_dist"),
    ("クーポン対象", "Coupon Eligible", "price_or_dist"),
    ("翌日配送", "Fast / Next-Day Ship", "price_or_dist"),
    ("冬タイヤ適合OK", "Winter Tire Fit OK", "spec_or_meal"),
    ("防水・防寒仕様", "Water/Windproof", "spec_or_meal"),
    ("非バッテリー品", "Non-Battery Item", "spec_or_meal"),
]
ch_target_col, ch_info_col = st.columns([1.6, 5.4])
with ch_target_col:
    st.selectbox(
        "Add Tag to Slot" if is_en_global else "チップ追加先",
        [slot_opt_1, slot_opt_2, slot_opt_3],
        key="chip_target_slot",
    )
with ch_info_col:
    st.write("")
    st.caption("💡 One-click condition tags:" if is_en_global else "💡 よく使う条件タグをワンクリック追加：")

chip_slot_map = {"候補①": 0, "候補②": 1, "候補③": 2, slot_opt_1: 0, slot_opt_2: 1, slot_opt_3: 2}
target_chip_idx = chip_slot_map.get(st.session_state.get("chip_target_slot", slot_opt_1), 0)

ch_cols = st.columns(len(chip_presets))
for ci, (ch_lbl_jp, ch_lbl_en, ch_field) in enumerate(chip_presets):
    ch_disp = ch_lbl_en if is_en_global else ch_lbl_jp
    with ch_cols[ci]:
        if st.button(f"+ {ch_disp}", key=f"bg_chip_{ci}", use_container_width=True):
            old_v = (st.session_state.battleground["slots"][target_chip_idx].get(ch_field) or "").strip()
            if ch_disp not in old_v:
                st.session_state.battleground["slots"][target_chip_idx][ch_field] = f"{old_v} / {ch_disp}".strip(" /")
                _sync_battleground_widget_keys(st.session_state.battleground)
                save_battleground(st.session_state.battleground)
                st.rerun()

slot_cols = st.columns(3)
updated_slots = []

for s_idx in range(3):
    s_item = st.session_state.battleground["slots"][s_idx]
    is_winner = bg_winner == (s_idx + 1)
    card_cls = "battle-slot-winner" if is_winner else "battle-slot-card"

    with slot_cols[s_idx]:
        st.markdown(f"<div class='{card_cls}'>", unsafe_allow_html=True)
        slot_num_badge = f"<span style='display:inline-block; background:#0f2c59; color:#ffffff; font-weight:800; font-size:0.75rem; padding:2px 9px; border-radius:999px; margin-right:6px;'>SLOT #{s_idx + 1}</span>"
        if is_winner:
            win_tag = "🏆 TOP PICK! SELECTED" if is_en_global else "🏆 最終決定！これに決めた"
            st.markdown(f"{slot_num_badge}<span class='battle-winner-badge'>{win_tag}</span>", unsafe_allow_html=True)
        else:
            sub_tag = "Price &amp; Spec Check" if is_en_global else "価格・仕様チェック"
            st.markdown(f"{slot_num_badge}<span style='font-size:0.78rem; font-weight:700; color:#475569;'>{sub_tag}</span>", unsafe_allow_html=True)

        _bg_rev = st.session_state.get("bg_sample_rev", 0)
        n_val = st.text_input(
            "Candidate Name (Shop / Model)" if is_en_global else "候補名（サイト名・型番など）",
            value=s_item.get("name", ""),
            key=f"bg_name_gear_{s_idx}_{_bg_rev}",
        )
        u_val = st.text_input(
            "Product / Search URL (Optional)" if is_en_global else "商品・検索URL（楽天・Yahoo!・Amazon等・任意）",
            value=s_item.get("url", ""),
            key=f"bg_url_gear_{s_idx}_{_bg_rev}",
            placeholder="https://...",
        )
        img_url_val = st.text_input(
            "🖼️ Photo URL (Optional)" if is_en_global else "🖼️ 現品画像URL（任意）",
            value=s_item.get("img_url", ""),
            key=f"bg_img_gear_{s_idx}_{_bg_rev}",
            placeholder="https://... (.jpg / .png / .webp)",
        )

        clean_img_u = (img_url_val or "").strip()
        if is_valid_url(clean_img_u):
            st.image(clean_img_u, caption=f"Preview #{s_idx + 1}" if is_en_global else f"現品プレビュー #{s_idx + 1}", use_container_width=True)
        else:
            vis_label = (n_val or (f"Pick #{s_idx + 1}" if is_en_global else f"候補{s_idx + 1}")).strip()
            vis_price = (s_item.get("price_or_dist") or ("No price set" if is_en_global else "価格未入力")).strip()
            st.markdown(
                f"""
                <div style='background:#f1f5f9; border:1px dashed #94a3b8; border-radius:8px; padding:6px 10px; margin:4px 0 8px 0; display:flex; justify-content:space-between; align-items:center; gap:8px;'>
                    <span style='font-size:0.8rem; font-weight:800; color:#0f2c59; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;'>🖼️ {vis_label}</span>
                    <span style='font-size:0.78rem; font-weight:800; color:#b91c1c; white-space:nowrap;'>{vis_price}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

        a1_val = st.text_input(
            "Price / Points / Coupon" if is_en_global else "価格・ポイント・クーポン",
            value=s_item.get("price_or_dist", ""),
            key=f"bg_a1_gear_{s_idx}_{_bg_rev}",
        )
        a2_val = st.text_input(
            "Size / Specs / Shipping" if is_en_global else "サイズ・仕様・発送・条件",
            value=s_item.get("spec_or_meal", ""),
            key=f"bg_a2_gear_{s_idx}_{_bg_rev}",
        )
        nt_val = st.text_input(
            "Notes (Pros / Cons)" if is_en_global else "ひとことメモ（決め手・気になる点）",
            value=s_item.get("note", ""),
            key=f"bg_note_gear_{s_idx}_{_bg_rev}",
        )
        st.markdown("</div>", unsafe_allow_html=True)

        updated_slot = {
            "name": n_val,
            "url": u_val,
            "img_url": img_url_val,
            "price_or_dist": a1_val,
            "spec_or_meal": a2_val,
            "note": nt_val,
        }
        updated_slots.append(updated_slot)

        act_c1, act_c2 = st.columns(2)
        with act_c1:
            pick_lbl = ("🏆 Selected" if is_winner else "🏆 Pick This") if is_en_global else ("🏆 決定中" if is_winner else "🏆 決定！")
            if st.button(
                pick_lbl,
                key=f"bg_win_gear_{s_idx}",
                type="primary" if is_winner else "secondary",
                use_container_width=True,
            ):
                st.session_state.battleground["slots"] = updated_slots
                st.session_state.battleground["winner_slot"] = 0 if is_winner else (s_idx + 1)
                save_battleground(st.session_state.battleground)
                st.rerun()
        with act_c2:
            if is_valid_url(u_val):
                st.link_button("🔗 Open Link" if is_en_global else "🔗 候補ページを開く", u_val.strip(), use_container_width=True)
            else:
                q_fallback = (n_val or "").strip() or (a2_val or "").strip() or ("Japan winter gear" if is_en_global else "冬装備")
                fb_links = generate_shop_links(q_fallback)
                st.link_button("🔎 Search Rakuten" if is_en_global else "🔎 楽天で検索", fb_links["rakuten"], use_container_width=True)

st.session_state.battleground["slots"] = updated_slots
save_battleground(st.session_state.battleground)

st.divider()

# ==========================================
# 7. 冬装備＆季節ピックアップ枠
# ==========================================
sec2_title = f"❄️ ② Seasonal &amp; Winter Gear Picks ({active_season_label_disp})" if is_en_global else f"❄️ ② 冬装備＆ピックアップ（{active_season['label']}）"
st.header(sec2_title)

tsubame_links = generate_shop_links("キャプテンスタッグ 燕三条 工具 包丁")
furusato_url = wrap_rakuten_affiliate(
    "https://search.rakuten.co.jp/search/mall/%E7%87%95%E4%B8%89%E6%9D%A1+%E3%81%B5%E3%82%8B%E3%81%95%E3%81%A8%E7%B4%8D%E7%A8%8E+%E5%B7%A5%E5%85%B7+%E5%8C%85%E4%B8%81/"
)

st.markdown(
    f"""
    <div class='winter-hub-box'>
        <span class='winter-hub-badge'>{active_season['badge']}</span>
        <h4 style='margin:4px 0 8px 0; color:#0c4a6e;'>{active_season['title_en'] if is_en_global else active_season['title_jp']}</h4>
        <p style='margin:0; font-size:0.92rem; color:#0f172a;'>
            {active_season['desc_en'] if is_en_global else active_season['desc_jp']}
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

for idx_g in range(0, len(WINTER_GEAR_CARDS), 2):
    row_cards = WINTER_GEAR_CARDS[idx_g : idx_g + 2]
    g_cols = st.columns(len(row_cards))
    for col_gi, g_info in enumerate(row_cards):
        with g_cols[col_gi]:
            raw_tag = g_info.get("tag", "")
            if " / " in raw_tag:
                tag_left, tag_right = raw_tag.split(" / ", 1)
                emoji_prefix = tag_left.split(" ", 1)[0] if " " in tag_left else ""
                en_part = tag_left.split(" ", 1)[1] if " " in tag_left else tag_left
                jp_part = tag_right.strip()
                if is_en_global:
                    disp_tag = tag_left
                elif is_scramble_global:
                    disp_tag = raw_tag
                else:
                    disp_tag = f"{emoji_prefix} {jp_part}（{en_part}）".strip()
            else:
                disp_tag = raw_tag
            main_g_title = g_info["title_en"] if is_en_global else g_info["title_jp"]
            sub_g_title = g_info["title_jp"] if is_en_global else g_info["title_en"]
            desc_g_text = g_info["desc_en"] if is_en_global else g_info["desc_jp"]
            deal_g_text = g_info.get("deal_note_en", g_info["deal_note"]) if is_en_global else g_info["deal_note"]
            st.markdown(
                f"""
                <div class='gear-card' translate='no'>
                    <span class='gear-tag'>{disp_tag}</span>
                    <h4 style='margin:4px 0 2px 0; color:#0f2c59;'>{main_g_title}</h4>
                    <div style='font-size:0.84rem; font-weight:700; color:#475569; margin-bottom:6px;'>{sub_g_title}</div>
                    <p style='margin:0; font-size:0.86rem; color:#1e293b;'>{desc_g_text}</p>
                    <div class='deal-highlight-box'>{deal_g_text}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            g_links_jp = generate_shop_links(g_info["query_jp"])
            g_links_en = generate_shop_links(g_info["query_en"])

            if is_en_global:
                gc1, gc2, gc3, gc4 = st.columns(4)
                with gc1:
                    st.link_button("🌍 Buyee", g_links_en["buyee"], type="primary", use_container_width=True)
                with gc2:
                    st.link_button("🇺🇸 eBay", g_links_en["ebay"], use_container_width=True)
                with gc3:
                    st.link_button("🛍️ Rakuten", g_links_jp["rakuten"], use_container_width=True)
                with gc4:
                    st.link_button("🛒 Amazon JP", g_links_jp["amazon"], use_container_width=True)
            else:
                gc1, gc2, gc3, gc4 = st.columns(4)
                with gc1:
                    st.link_button("🛍️ 楽天で探す", g_links_jp["rakuten"], type="primary", use_container_width=True)
                with gc2:
                    st.link_button("🛒 Amazonで探す", g_links_jp["amazon"], use_container_width=True)
                with gc3:
                    st.link_button("🌍 Buyee海外向け", g_links_en["buyee"], use_container_width=True)
                with gc4:
                    st.link_button("🇺🇸 eBay相場比較", g_links_en["ebay"], use_container_width=True)

if is_en_global:
    faq_html = """
    <div class='shipping-faq-box'>
        <div class='shipping-faq-title'>📦 Overseas Shipping, Fukubukuro &amp; Winter Gear Notes (Buyee / eBay)</div>
        <div class='shipping-faq-grid'>
            <div class='shipping-faq-item'>
                <strong>✈️ Estimated Transit:</strong><br>
                Domestic dispatch (2–5 days; pre-order Fukubukuro ships on release) + <strong>International Air (~2–10 days after warehouse arrival)</strong>. eBay direct shipping is typically 5–14 days.
            </div>
            <div class='shipping-faq-item'>
                <strong>💴 Fees &amp; Shipping:</strong><br>
                Buyee service fee starts around <strong>300 JPY per order</strong> + international shipping by weight/box size. Heavy tires or large roof boxes are often better checked locally or via domestic stores.
            </div>
            <div class='shipping-faq-item'>
                <strong>🔋 Battery Restrictions:</strong><br>
                Items with built-in <strong>Li-ion batteries</strong> (cordless power tools, heated gear) may face air shipping limits. Non-battery tools, blades, winter wear &amp; retro games are smoother.
            </div>
        </div>
    </div>
    """
else:
    faq_html = """
    <div class='shipping-faq-box'>
        <div class='shipping-faq-title'>📦 海外発送・福袋＆冬装備チェック時の目安（Buyee / eBay）</div>
        <div class='shipping-faq-grid'>
            <div class='shipping-faq-item'>
                <strong>✈️ 到着日数の目安：</strong><br>
                国内配送（2〜5日／予約福袋は発送開始後）＋ <strong>国際航空便（出荷後 約2〜10日）</strong>。eBay直送も通常5〜14日程度が目安です。
            </div>
            <div class='shipping-faq-item'>
                <strong>💴 手数料・送料の目安：</strong><br>
                Buyee代行手数料 <strong>1注文 300円〜</strong> ＋ 国際配送料（重量・箱サイズに応じて変動。大型のタイヤ・ルーフボックスは国内通販や地元検索も要確認）。
            </div>
            <div class='shipping-faq-item'>
                <strong>🔋 バッテリー商品の注意：</strong><br>
                <strong>リチウムイオン電池</strong>内蔵の充電式工具や電熱機器は航空便制限がかかる場合があります。非バッテリー工具・刃物・防寒ウェア・懐ゲーが安心です。
            </div>
        </div>
    </div>
    """
st.markdown(faq_html, unsafe_allow_html=True)

if is_en_global:
    st.markdown(
        """
        <div class='featured-hub-box'>
            <span class='featured-hub-badge'>★ TSUBAME-SANJO CRAFT &amp; OUTDOOR ★</span>
            <h4 style='margin:4px 0 8px 0; color:#0f2c59;'>🛠️ Tsubame-Sanjo Craft Tools &amp; CAPTAIN STAG Gear Guide</h4>
            <p style='margin:0; font-size:0.92rem; color:#1e293b;'>
                Explore Tsubame-Sanjo metalwork, blades, precision tools &amp; <strong>CAPTAIN STAG</strong> camping gear across <strong>Rakuten, Amazon JP, Yahoo! JP &amp; Buyee</strong>.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    fh1, fh2, fh3, fh4 = st.columns(4)
    with fh1:
        st.link_button("🎁 Rakuten CAPTAIN STAG / Sanjo", furusato_url, type="primary", use_container_width=True)
    with fh2:
        st.link_button("🛒 Amazon JP (CAPTAIN STAG)", tsubame_links["amazon"], use_container_width=True)
    with fh3:
        st.link_button("🛍️ Yahoo! JP (CAPTAIN STAG)", tsubame_links["yahoo"], use_container_width=True)
    with fh4:
        st.link_button("🌍 Buyee CAPTAIN STAG", tsubame_links["buyee"], use_container_width=True)
else:
    st.markdown(
        """
        <div class='featured-hub-box'>
            <span class='featured-hub-badge'>★ TSUBAME-SANJO CRAFT &amp; OUTDOOR ★</span>
            <h4 style='margin:4px 0 8px 0; color:#0f2c59;'>🛠️ 燕三条「ストックバスターズ」＆地元「キャプテンスタッグ」厳選ガイド</h4>
            <p style='margin:0; font-size:0.92rem; color:#1e293b;'>
                燕三条の金物・刃物・職人ツールや『キャプテンスタッグ』のアウトドアギアを、<strong>ふるさと納税・通販・Buyee・eBay</strong>からすぐチェックできます。
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    fh1, fh2, fh3, fh4 = st.columns(4)
    with fh1:
        st.link_button("🎁 燕三条 ふるさと納税（楽天）", furusato_url, type="primary", use_container_width=True)
    with fh2:
        st.link_button("🛒 燕三条・キャプテンスタッグ（Amazon）", tsubame_links["amazon"], use_container_width=True)
    with fh3:
        st.link_button("🛍️ 燕三条・キャプテンスタッグ（Yahoo!）", tsubame_links["yahoo"], use_container_width=True)
    with fh4:
        st.link_button("🌍 Buyeeで海外発送・検索", tsubame_links["buyee"], use_container_width=True)

if is_en_global or is_scramble_global:
    st.markdown(
        """
        <div class='proxy-hub-box' translate='no'>
            <h4 style='margin:0 0 6px 0; color:#92400e;'>📦 OVERSEAS SOURCING / Buyee &amp; Import / Customs Notice</h4>
            <p style='margin:0; font-size:0.9rem; color:#451a03;'>
                Buyee ships via international air in ~2–10 days after Japan warehouse arrival (service fee from ~300 JPY).<br>
                <strong>⚠️ Import &amp; Customs Check:</strong> Please check local import rules in advance—especially for <strong>knives/tools, Li-ion battery items, and oversized auto parts</strong>.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    px1, px2, px3 = st.columns(3)
    with px1:
        if is_valid_url(PROXY_REQUEST_URL):
            st.link_button("✉️ Request Item / Lucky Bag Search", PROXY_REQUEST_URL, type="primary", use_container_width=True)
        else:
            st.link_button("🔍 Search Japan Gear on Buyee", tsubame_links["buyee"], type="primary", use_container_width=True)
    with px2:
        st.link_button("🇺🇸 Compare Prices on eBay", tsubame_links["ebay"], use_container_width=True)
    with px3:
        st.link_button("🤝 Browse Local Jimoty Deals", tsubame_links["jmty"], use_container_width=True)

st.divider()

# ==========================================
# 8. 冬装備＆お宝アイテム追加フォーム
# ==========================================
st.header("📥 ③ Add Gear, Fukubukuro or Find" if is_en_global else "📥 ③ 冬装備・お宝アイテムを追加")

if st.session_state.post_message:
    m_type_msg, m_text_msg = st.session_state.post_message
    if m_type_msg == "success":
        st.success(m_text_msg)
    elif m_type_msg == "warning":
        st.warning(m_text_msg)
    else:
        st.info(m_text_msg)
    st.session_state.post_message = None

st.markdown(
    "**⚡ Quick Presets (One-click fill for winter gear, Fukubukuro, J-tools & parts):**"
    if is_en_global
    else "**⚡ クイックプリセット（ワンクリックで冬装備・福袋・工具・パーツの入力欄に反映）：**"
)
p_cols = st.columns(len(QUICK_PRESETS))
for p_idx, preset in enumerate(QUICK_PRESETS):
    with p_cols[p_idx]:
        p_btn_lbl = preset.get("label_en", preset["label"]) if is_en_global else preset["label"]
        if st.button(p_btn_lbl, key=f"preset_btn_{p_idx}", use_container_width=True):
            apply_quick_preset(preset, mode_label=global_mode)
            st.rerun()

st.text_input(
    "Title (Auto-detects category; optional if keyword is entered)" if is_en_global else "タイトル（入力するとジャンル自動判定・空欄でもキーワードから自動生成）",
    key="title_input",
    placeholder="e.g. Winter tires 205/60R16 / Sanjo nippers / New Year Fukubukuro" if is_en_global else "例：スタッドレスタイヤ 205/60R16 ／ 燕三条 ニッパー ／ 初売り福袋",
    on_change=on_title_change,
)

c_cat, c_kw = st.columns(2)
with c_cat:
    selected_category = st.selectbox(
        "Category" if is_en_global else "ジャンル選択",
        list(CATEGORY_STYLES.keys()),
        key="category_select",
        format_func=lambda k: get_category_display_label(k, global_mode),
    )
with c_kw:
    st.text_input(
        "Search Keyword (Used for shop search buttons)" if is_en_global else "検索キーワード（各モールの検索ボタンに反映）",
        key="keyword_input",
        placeholder="e.g. winter tire 16 inch jacket" if is_en_global else "例：スタッドレスタイヤ 16インチ 防寒ジャケット",
    )

st.text_input(
    "Reference URL (Optional)" if is_en_global else "参考URL（商品ページ・メーカーページなど・任意）",
    key="url_input",
    placeholder="https://...",
)

aff_col1, aff_col2 = st.columns([3, 1.5])
with aff_col1:
    st.text_input(
        "Featured / Affiliate Link URL (Optional)" if is_en_global else "特選リンクURL（任意・どこでもリンクやおすすめ商品URLなど）",
        key="affiliate_url_input",
        placeholder="https://...",
    )
with aff_col2:
    st.text_input(
        "Featured Button Label" if is_en_global else "特選ボタン表示名",
        key="affiliate_label_input",
        placeholder="🎯 Featured Pick" if is_en_global else "🎯 おじリンゴ特選リンク",
    )

st.text_area(
    "Notes & Comparison Points (Size, fitment, price, shipping)" if is_en_global else "メモ・比較ポイント（サイズ・適合・価格・注意点など）",
    key="comment_input",
    placeholder="e.g. Fitment verified, check promo timing, non-battery item" if is_en_global else "例：サイズ適合確認済み、ポイント還元が高いタイミングを狙う、非バッテリー品など",
    height=76,
)

up_c1, up_c2 = st.columns(2)
with up_c1:
    uploaded_photo = st.file_uploader(
        "📷 Photo (Optional)" if is_en_global else "📷 現品・メモ写真（任意）",
        type=["png", "jpg", "jpeg", "webp", "gif"],
        key="photo_uploader_main",
    )
with up_c2:
    uploaded_video = st.file_uploader(
        "🎬 Video (Optional · mp4 / mov / webm)" if is_en_global else "🎬 動画（任意・mp4 / mov / webm）",
        type=["mp4", "mov", "webm", "m4v"],
        key="video_uploader_main",
    )

btn_text = "🚀 POST to Sharepile" if is_en_global else ("🔥 「しぇあぷる」に装備・お宝を追加 / Post" if is_scramble_global else "🔥 「しぇあぷる」に装備・お宝を追加")
if st.button(btn_text, type="primary", use_container_width=True):
    handle_post(selected_category, uploaded_photo, uploaded_video, mode_label=global_mode)
    st.rerun()

st.divider()

# ==========================================
# 9. 冬装備＆お宝一覧表示
# ==========================================
st.header("💎 ④ Gear &amp; Shopping List" if is_en_global else "💎 ④ 冬装備＆お宝リスト")

f1, f2, f3 = st.columns([3, 1, 1])
with f1:
    filter_options = ["すべて表示"] + list(CATEGORY_STYLES.keys())
    selected_filter = st.selectbox(
        "Filter by category" if is_en_global else "ジャンルで絞り込む",
        filter_options,
        format_func=lambda k: ("All Categories" if is_en_global else "すべて表示") if k == "すべて表示" else get_category_display_label(k, global_mode),
    )
with f2:
    st.write("")
    st.write("")
    if st.button("🔄 Refresh" if is_en_global else "🔄 表示更新", use_container_width=True):
        with st.spinner("Refreshing..." if is_en_global else "更新中..."):
            time.sleep(0.2)
        st.rerun()
with f3:
    st.write("")
    st.write("")
    if st.button(
        "✨ Reset Defaults" if is_en_global else "✨ 初期リスト復元",
        use_container_width=True,
        help="Reload default winter gear, Fukubukuro, J-tools, SUV, fishing & retro items" if is_en_global else "冬装備・福袋・工具・SUV・釣具・懐ゲーの初期リストを再読み込みします",
    ):
        st.session_state.shared_items = build_default_items()
        save_items(st.session_state.shared_items)
        st.rerun()

all_badges = [v["badge"] for v in CATEGORY_STYLES.values()] + [v.get("badge_en", "") for v in CATEGORY_STYLES.values()] + ["【冬装備・お宝厳選】", "【マニア厳選】", "[GEAR PICK]"]

for idx, item in enumerate(list(st.session_state.shared_items)):
    item_cat = normalize_category_label(item.get("category"))
    if selected_filter != "すべて表示" and item_cat != selected_filter:
        continue

    raw_query = item.get("search_keyword", "").strip()
    if not raw_query:
        raw_query = item.get("title", "")
        for b in all_badges:
            if b:
                raw_query = raw_query.replace(b, "")
        raw_query = raw_query.strip() or item_cat

    links = generate_shop_links(raw_query)
    btn_labels = get_button_labels(item_cat, global_mode, active_season_key=active_season_key)
    style = CATEGORY_STYLES.get(item_cat, {"accent": "#1d4ed8"})
    aff_url = item.get("affiliate_url", "").strip()
    aff_label = item.get("affiliate_label", "").strip() or ("🎯 Featured Pick" if is_en_global else "🎯 おじリンゴ特選リンク")
    src_url = item.get("source_url", "").strip()

    disp_item_title = (item.get("title_en") or item.get("title") or "Untitled Item") if is_en_global else (item.get("title") or "無題アイテム")
    disp_item_comment = (item.get("comment_en") or item.get("comment") or "") if is_en_global else (item.get("comment") or "")

    with st.container(border=True):
        top_l, top_r = st.columns([5, 1])
        with top_l:
            st.caption(get_category_display_label(item_cat, global_mode))
        with top_r:
            if st.button("Delete" if is_en_global else "削除", key=f"del_{idx}", use_container_width=True):
                removed = st.session_state.shared_items.pop(idx)
                remove_media_files(removed)
                save_items(st.session_state.shared_items)
                st.rerun()

        vid_p = item.get("video_path")
        img_p = item.get("image_path")
        m_type = item.get("media_type", "ad_fallback")

        left_col, right_col = st.columns([1.8, 3.2])
        with left_col:
            if m_type == "video" and is_valid_file(vid_p):
                st.markdown(f"<div class='travel-log-badge'>{'🎬 Video Note' if is_en_global else '🎬 動画メモ'}</div>", unsafe_allow_html=True)
                st.video(vid_p)
            elif m_type == "photo" and is_valid_file(img_p):
                st.markdown(f"<div class='travel-log-badge'>{'📷 Gear Photo' if is_en_global else '📷 現品・メモ写真'}</div>", unsafe_allow_html=True)
                st.image(img_p, use_container_width=True)
            else:
                ad_c1, ad_c2 = st.columns([1, 2.4])
                with ad_c1:
                    render_ojiringo(size=68)
                with ad_c2:
                    card_box_title = "🛒 Shop &amp; Price Check" if is_en_global else "🛒 ショップ・相場比較リンク"
                    card_box_desc = (
                        f"Check stock, pricing &amp; global listings for \"<strong>{raw_query}</strong>\" below."
                        if is_en_global
                        else f"「<strong>{raw_query}</strong>」の在庫・価格・海外相場を下のボタンからチェックできます。"
                    )
                    st.markdown(
                        f"""
                        <div class='ad-entry-box' style='border-color:{style["accent"]};'>
                            <div class='ad-entry-title' style='color:{style["accent"]};'>{card_box_title}</div>
                            <p class='ad-entry-desc'>{card_box_desc}</p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        with right_col:
            st.subheader(disp_item_title)
            st.write(disp_item_comment)
            extra_btn_cols = []
            if is_valid_url(aff_url):
                extra_btn_cols.append(("aff", aff_label, aff_url))
            if is_valid_url(src_url):
                extra_btn_cols.append(("src", "🔗 Reference Page" if is_en_global else "🔗 参考ページを開く", src_url))
            if extra_btn_cols:
                ecols = st.columns(len(extra_btn_cols))
                for i_e, (kind_e, lbl_e, url_e) in enumerate(extra_btn_cols):
                    with ecols[i_e]:
                        st.link_button(lbl_e, url_e, type="primary" if kind_e == "aff" else "secondary")

        if is_en_global:
            b1, b2, b3, b4 = st.columns(4)
            with b1:
                st.link_button(btn_labels["buyee"], links["buyee"], use_container_width=True)
            with b2:
                st.link_button(btn_labels["ebay"], links["ebay"], use_container_width=True)
            with b3:
                st.link_button(btn_labels["amazon"], links["amazon"], use_container_width=True)
            with b4:
                st.link_button(btn_labels["rakuten"], links["rakuten"], use_container_width=True)
        elif global_mode == "🇯🇵 国内マニア向け (Japanese)":
            b1, b2, b3, b4, b5 = st.columns(5)
            with b1:
                st.link_button(btn_labels["amazon"], links["amazon"], use_container_width=True)
            with b2:
                st.link_button(btn_labels["rakuten"], links["rakuten"], use_container_width=True)
            with b3:
                st.link_button(btn_labels["jmty"], links["jmty"], use_container_width=True)
            with b4:
                st.link_button(btn_labels["buyee"], links["buyee"], use_container_width=True)
            with b5:
                st.link_button(btn_labels["ebay"], links["ebay"], use_container_width=True)
        else:
            b1, b2, b3, b4, b5 = st.columns(5)
            with b1:
                st.link_button(btn_labels["buyee"], links["buyee"], use_container_width=True)
            with b2:
                st.link_button(btn_labels["amazon"], links["amazon"], use_container_width=True)
            with b3:
                st.link_button(btn_labels["jmty"], links["jmty"], use_container_width=True)
            with b4:
                st.link_button(btn_labels["rakuten"], links["rakuten"], use_container_width=True)
            with b5:
                st.link_button(btn_labels["ebay"], links["ebay"], use_container_width=True)

        pr_note_txt = (
            "※External shop, Fukubukuro &amp; proxy links may include affiliate or search redirect paths (PR)."
            if is_en_global
            else "※外部ショップ・福袋・転送リンクにはアフィリエイトまたは検索導線が含まれる場合があります（PR）。"
        )
        st.markdown(
            f"<div class='pr-disclosure-note'>{pr_note_txt}</div>",
            unsafe_allow_html=True,
        )

footer_line1 = (
    "🍎 <strong><span translate='no'>しぇあぷる - Japan Spirit -</span></strong> ｜ Winter Gear, Fukubukuro &amp; Global Shop Comparison"
    if is_en_global
    else "🍎 <strong><span translate='no'>しぇあぷる - Japan Spirit -</span></strong> ｜ 冬装備・年末初売り福袋・お宝ギア比較＆国内外ショップ導線"
)
footer_line2 = (
    "\"しぇあぷる - Japan Spirit -\" participates in affiliate programs including Amazon Associates and shop search links (PR)."
    if is_en_global
    else "※「しぇあぷる - Japan Spirit -」はAmazonアソシエイト・プログラムおよび各種アフィリエイト／ショップ検索導線を活用しています（PR）。"
)
st.markdown(
    f"""
    <div class='footer-box'>
        {footer_line1}<br>
        <span style='font-size:0.78rem; color:#64748b;'>{footer_line2}</span>
    </div>
    """,
    unsafe_allow_html=True,
)
