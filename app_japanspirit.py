import base64
import json
import os
import subprocess
import time
import urllib.parse
import uuid

import streamlit as st
from PIL import Image, ImageDraw

# ==========================================
# 1. ページ設定＆アフィリエイト・収益導線一括設定定数
# ==========================================
st.set_page_config(
    page_title="しぇあぷる - Japan Spirit -",
    page_icon="🍎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ★ 将来ご自身のIDやフォームURLを取得したら、以下を書き換えるだけで全リンクに反映されます
AMAZON_TAG = "sharepile-22"
# 楽天アフィリエイトID（例: "12345678.abcdef12.87654321.fedcba98"）。空欄の場合は通常の楽天検索URLになります
RAKUTEN_AFF_ID = ""
# Buyee 提携ASPトラッキングURLプレフィックス（A8やバリューコマース等の遷移先URLがある場合に設定）
BUYEE_AFF_PREFIX = ""
# eBay Partner Network (EPN) のキャンペーンID（例: "5339000000"）。空欄の場合は通常eBay検索URLになります
EBAY_CAMPID = ""
# 楽天トラベル（燕三条・弥彦エリア宿検索のアフィリエイトURLがあれば設定）
RAKUTEN_TRAVEL_AFF_URL = "https://search.travel.rakuten.co.jp/ds/undated/search?f_teikei=&f_heya_su=1&f_otona_su=1&f_kin2=0&f_kin=0&f_s1=0&f_s2=0&f_y1=0&f_y2=0&f_y3=0&f_y4=0&f_query=%E7%87%95%E4%B8%89%E6%9D%A1%E3%83%BB%E5%BC%A5%E5%BD%A6%E6%B8%A9%E6%B3%89"
# 楽天トラベル（冬の温泉・スキー遠征エリア宿検索のアフィリエイトURLがあれば設定）
WINTER_ONSEN_TRAVEL_URL = "https://search.travel.rakuten.co.jp/ds/undated/search?f_teikei=&f_heya_su=1&f_otona_su=1&f_kin2=0&f_kin=0&f_s1=0&f_s2=0&f_y1=0&f_y2=0&f_y3=0&f_y4=0&f_query=%E8%B6%8A%E5%BE%8C%E6%B9%AF%E6%B2%A2%20%E6%B8%A9%E6%B3%89"
# 海外ファン向け「代理購入・日本お宝探索依頼（GoogleフォームやSNS DM等のURL）」
PROXY_REQUEST_URL = ""

DATA_FILE = "shareple_data.json"
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
CUTOUT_CACHE_PATH = os.path.join(UPLOAD_DIR, ".ojiringo_circle_cache.png")

CIRCLE_RADIUS_RATIO = 0.44

CATEGORY_STYLES = {
    "♨️ 日帰り温泉 (Onsen)": {
        "badge": "【秘湯・名湯＆ご当地グルメ】",
        "accent": "#be123c",
        "is_trip": True,
        "keywords": [
            "温泉", "露天風呂", "サウナ", "秘湯", "日帰り", "銭湯",
            "湯治", "ゆとり館", "道の駅", "スキー", "スノボ", "伊香保", "草津", "越後湯沢", "会津", "箱根", "登別", "ニセコ",
        ],
    },
    "🚗 逆輸入車・SUV": {
        "badge": "【オーナーズ極秘メモ】",
        "accent": "#1d4ed8",
        "is_trip": True,
        "keywords": [
            "suv", "4wd", "逆輸入", "usdm", "セコイア", "sequoia",
            "ランクル", "ランドクルーザー", "ジムニー", "jeep", "ジープ",
            "タイヤ", "スタッドレス", "ルーフボックス", "スキーキャリア", "遠征", "車中泊",
        ],
    },
    "🛠️ 燕三条工具 (J-Tools)": {
        "badge": "【一生モノの逸品】",
        "accent": "#b45309",
        "is_trip": False,
        "keywords": [
            "マキタ", "makita", "電動工具", "工具", "ニッパー", "ペンチ",
            "ドライバー", "レンチ", "インパクト", "ドリル", "ノコギリ",
            "燕三条", "ストックバスターズ", "包丁", "砥石", "ハイコーキ", "bosch", "ボッシュ", "olfa", "silky",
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
    "もつ煮": [
        "道の駅 よしおか温泉",
        "道の駅 霊山たけやま",
        "道の駅 ばんだい",
        "道の駅 かつら",
    ],
    "焼きまんじゅう": [
        "道の駅 霊山たけやま",
        "道の駅 六合",
        "道の駅 玉村宿",
    ],
    "水沢うどん": [
        "道の駅 よしおか温泉",
        "道の駅 くらぶち小栗の里",
        "道の駅 霊山たけやま",
    ],
    "へぎそば": [
        "道の駅 南魚沼",
        "道の駅 みつまた",
        "道の駅 塩沢石打",
    ],
    "タレかつ丼": [
        "道の駅 南魚沼",
        "道の駅 國上",
        "道の駅 燕三条地場産センター",
    ],
    "背脂ラーメン": [
        "道の駅 國上",
        "道の駅 燕三条地場産センター",
        "道の駅 SORAIRO国上",
    ],
    "喜多方ラーメン": [
        "道の駅 喜多の郷",
        "道の駅 ばんだい",
        "道の駅 会津柳津",
    ],
    "あんこう鍋・あん肝": [
        "道の駅 かつら",
        "道の駅 日立おさかなセンター周辺",
        "道の駅 みと",
    ],
    "ジンギスカン・海鮮": [
        "道の駅 ニセコビュープラザ",
        "道の駅 うとろ・シリエトク",
        "道の駅 摩周温泉",
    ],
    "飛騨牛・高山ラーメン": [
        "道の駅 ななもり清見",
        "道の駅 ひだ朝日村",
        "道の駅 飛騨街道なぎさ",
    ],
    "讃岐うどん・骨付鳥": [
        "道の駅 滝宮",
        "道の駅 源平の里むれ",
        "道の駅 恋人の聖地宇多津臨海パーク",
    ],
    "ちゃんぽん・地鶏グルメ": [
        "道の駅 むなかた",
        "道の駅 阿蘇",
        "道の駅 ゆふいん",
    ],
}

DESTINATION_SUGGESTIONS = {
    "伊香保・草津（群馬）": {
        "gourmet": ["もつ煮", "水沢うどん", "焼きまんじゅう", "湯の花まんじゅう"],
        "michinoeki": ["道の駅 よしおか温泉", "道の駅 霊山たけやま", "道の駅 六合", "道の駅 くらぶち小栗の里"],
        "sample_title": "伊香保・草津エリア 立ち寄り湯＆もつ煮・名物グルメ巡り",
        "sample_memo": "冷えた体を温める名湯・立ち寄り湯と、帰り道に楽しめるもつ煮や焼きまんじゅう・道の駅グルメ。",
    },
    "越後湯沢・魚沼（新潟）": {
        "gourmet": ["へぎそば", "タレかつ丼", "魚沼コシヒカリおにぎり", "笹だんご"],
        "michinoeki": ["道の駅 南魚沼", "道の駅 みつまた", "道の駅 ゆのたに", "道の駅 塩沢石打"],
        "sample_title": "越後湯沢・魚沼エリア 温泉＆スキー帰り×ご当地グルメ",
        "sample_memo": "雪道や山間部の温泉・スキー遠征を支える冬装備と、帰りに楽しめる魚沼グルメ。",
    },
    "燕三条・弥彦（新潟）": {
        "gourmet": ["背脂ラーメン", "タレかつ丼", "カレー中華そば", "笹だんご"],
        "michinoeki": ["道の駅 國上", "道の駅 燕三条地場産センター", "道の駅 SORAIRO国上", "道の駅 じょんのびの里高柳"],
        "sample_title": "燕三条・弥彦エリア 温泉＆ストックバスターズ・物販巡り",
        "sample_memo": "職人ツール・刃物やアウトレット巡りとあわせて楽しみたい弥彦・燕三条の温泉と地元グルメ。",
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
    "北海道エリア（ニセコ・登別・道東等）": {
        "gourmet": ["ジンギスカン・海鮮", "スープカレー", "豚丼", "ザンギ"],
        "michinoeki": ["道の駅 ニセコビュープラザ", "道の駅 うとろ・シリエトク", "道の駅 摩周温泉", "道の駅 あしょろ銀河ホール21"],
        "sample_title": "北海道・ニセコエリア 温泉・スキー遠征＆ご当地グルメ",
        "sample_memo": "パウダースノーと温泉・スキー遠征を支える冬装備と、帰りに味わいたいニセコ・北海道グルメ。",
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
        "label": "♨️ 温泉＆もつ煮・グルメ",
        "category": "♨️ 日帰り温泉 (Onsen)",
        "destination": "伊香保・草津（群馬）",
        "title": "伊香保・草津エリア 立ち寄り湯＆もつ煮・焼きまんじゅう",
        "gourmet": "もつ煮",
        "michinoeki": "道の駅 よしおか温泉",
        "comment": "冷えた体を温める名湯・立ち寄り湯と、帰り道に楽しめるもつ煮や焼きまんじゅう・道の駅グルメ。",
    },
    {
        "label": "❄️ 北海道・ニセコ遠征",
        "category": "♨️ 日帰り温泉 (Onsen)",
        "destination": "北海道エリア（ニセコ・登別・道東等）",
        "title": "北海道・ニセコエリア 温泉・スキー遠征＆ジンギスカン・海鮮",
        "gourmet": "ジンギスカン・海鮮",
        "michinoeki": "道の駅 ニセコビュープラザ",
        "comment": "パウダースノーと温泉・スキー遠征を支える冬装備と、帰りに味わいたいニセコ・北海道グルメ。",
    },
    {
        "label": "🚗 スキー＆SUV冬支度",
        "category": "🚗 逆輸入車・SUV",
        "destination": "越後湯沢・魚沼（新潟）",
        "title": "越後湯沢・魚沼 雪道＆スキー遠征ルーフボックス・スタッドレス",
        "gourmet": "へぎそば",
        "michinoeki": "道の駅 南魚沼",
        "comment": "雪道や山間部の温泉・スキー遠征を支える冬装備と、帰りに楽しめる魚沼グルメ。",
    },
    {
        "label": "🛠️ 燕三条・工具＆刃物",
        "category": "🛠️ 燕三条工具 (J-Tools)",
        "destination": "燕三条・弥彦（新潟）",
        "title": "燕三条 ストックバスターズ＆職人ニッパー・包丁ハンティング",
        "gourmet": "背脂ラーメン",
        "michinoeki": "道の駅 國上",
        "comment": "職人ツール・刃物やアウトレット巡りとあわせて楽しみたい弥彦・燕三条の温泉と地元グルメ。",
    },
    {
        "label": "🎣 冬の釣り・タックル",
        "category": "🎣 釣り (Fishing)",
        "destination": "水戸・大洗・那珂湊（茨城）",
        "title": "冬のソルトルアー・メタルジグ＆防寒タックル厳選",
        "gourmet": "あんこう鍋・あん肝",
        "michinoeki": "道の駅 かつら",
        "comment": "冬の海幸や立ち寄り湯と、ドライブ帰りに立ち寄りたい道の駅・ご当地グルメ。",
    },
    {
        "label": "🎮 懐ゲー・懐メロ",
        "category": "🎮 懐ゲー・懐メロ (Retro)",
        "destination": "",
        "title": "スーパーファミコン＆90年代名作ソフト・サントラ掘り出し",
        "gourmet": "",
        "michinoeki": "",
        "comment": "あの頃のレトロゲームや懐メロの相場チェック・お宝探し導線。",
    },
]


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
    for key, val in DESTINATION_SUGGESTIONS.items():
        if cleaned and any(part in cleaned for part in ["伊香保", "草津", "群馬"]) and "群馬" in key:
            return val
        if cleaned and any(k in cleaned for k in ["湯沢", "魚沼", "新潟"]) and "魚沼" in key:
            return val
        if cleaned and any(k in cleaned for k in ["燕三条", "弥彦", "ストックバスターズ"]) and "燕三条" in key:
            return val
        if cleaned and any(k in cleaned for k in ["会津", "裏磐梯", "猪苗代", "福島"]) and "会津" in key:
            return val
        if cleaned and any(k in cleaned for k in ["水戸", "大洗", "那珂湊", "茨城"]) and "水戸" in key:
            return val
        if cleaned and any(k in cleaned for k in ["箱根", "伊豆", "湘南", "静岡", "神奈川"]) and "箱根" in key:
            return val
        if cleaned and any(k in cleaned for k in ["北海道", "ニセコ", "倶知安", "札幌", "登別", "函館", "旭川", "帯広", "釧路"]) and "北海道" in key:
            return val
        if cleaned and any(k in cleaned for k in ["高山", "飛騨", "富山", "石川", "金沢", "福井", "岐阜"]) and "北陸" in key:
            return val
        if cleaned and any(k in cleaned for k in ["京都", "大阪", "兵庫", "神戸", "岡山", "広島", "香川", "愛媛"]) and "関西" in key:
            return val
        if cleaned and any(k in cleaned for k in ["福岡", "大分", "別府", "湯布院", "熊本", "阿蘇", "長崎", "鹿児島", "沖縄"]) and "九州" in key:
            return val

    base_place = cleaned if cleaned else "行きたい場所"
    return {
        "gourmet": ["もつ煮", f"{base_place} 名物グルメ", "ご当地B級グルメ", "地元ラーメン・定食"],
        "michinoeki": [f"道の駅 {base_place}周辺", f"{base_place} 最寄りの道の駅", "立ち寄り直売所・温泉"],
        "sample_title": f"{base_place} 立ち寄り湯＆ご当地グルメ・道の駅メモ",
        "sample_memo": f"{base_place}エリアの温泉・お出かけを支える装備と、帰りに楽しみたい{base_place}のご当地グルメ＆立ち寄りメモ。",
    }


def generate_travel_and_spot_links(dest_text, gourmet_text, michinoeki_text):
    area_q = (dest_text or "").strip() or (michinoeki_text or "").strip() or (gourmet_text or "").strip() or "温泉 道の駅"
    spot_q = (michinoeki_text or "").strip() or (f"道の駅 {dest_text.strip()}" if (dest_text or "").strip() else "全国の道の駅")
    food_q = (gourmet_text or "").strip() or (f"{dest_text.strip()} ご当地グルメ お取り寄せ" if (dest_text or "").strip() else "ご当地B級グルメ お取り寄せ")

    hotel_url = f"https://search.travel.rakuten.co.jp/ds/undated/search?f_query={urllib.parse.quote(area_q)}"
    michinoeki_search_url = f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(spot_q)}"
    food_rakuten_url = wrap_rakuten_affiliate(f"https://search.rakuten.co.jp/search/mall/{urllib.parse.quote(food_q)}/")
    food_amazon_url = f"https://www.amazon.co.jp/s?k={urllib.parse.quote(food_q)}{f'&tag={urllib.parse.quote(AMAZON_TAG.strip())}' if AMAZON_TAG.strip() else ''}"

    return {
        "area_label": area_q,
        "spot_label": spot_q,
        "food_label": food_q,
        "hotel_url": hotel_url,
        "michinoeki_search_url": michinoeki_search_url,
        "food_rakuten_url": food_rakuten_url,
        "food_amazon_url": food_amazon_url,
    }


def find_ojiringo_path():
    candidates = [
        "ojiringo.png",
        "ojiringo.jpg",
        "ojiringo.jpeg",
        "ojiringo.webp",
        os.path.join(UPLOAD_DIR, "ojiringo.png"),
        os.path.join(UPLOAD_DIR, "ojiringo.jpg"),
        os.path.join(UPLOAD_DIR, "ojiringo.jpeg"),
        os.path.join(UPLOAD_DIR, "ojiringo.webp"),
    ]
    for path in candidates:
        if os.path.exists(path) and os.path.getsize(path) > 200:
            return path
    return None


OJIRINGO_PATH = find_ojiringo_path()


def build_circle_ojiringo(src_path, cache_path, radius_ratio=CIRCLE_RADIUS_RATIO):
    src_mtime = os.path.getmtime(src_path)
    if (
        os.path.exists(cache_path)
        and os.path.getmtime(cache_path) >= src_mtime
        and os.path.getsize(cache_path) > 200
    ):
        return cache_path

    with Image.open(src_path) as im:
        rgba = im.convert("RGBA")
        w, h = rgba.size
        cx, cy = w // 2, h // 2
        radius = int(min(w, h) * radius_ratio)

        scale = 4
        mask_large = Image.new("L", (w * scale, h * scale), 0)
        draw = ImageDraw.Draw(mask_large)
        left_l = (cx - radius) * scale
        top_l = (cy - radius) * scale
        right_l = (cx + radius) * scale
        bottom_l = (cy + radius) * scale
        draw.ellipse((left_l, top_l, right_l, bottom_l), fill=255)
        mask = mask_large.resize((w, h), Image.Resampling.LANCZOS)

        crop_box = (
            max(0, cx - radius),
            max(0, cy - radius),
            min(w, cx + radius),
            min(h, cy + radius),
        )
        cropped = rgba.crop(crop_box)
        cropped_mask = mask.crop(crop_box)
        cropped.putalpha(cropped_mask)

        cropped.save(cache_path, format="PNG")
        return cache_path


@st.cache_data(show_spinner=False)
def get_ojiringo_data_uri(img_path, radius_ratio=CIRCLE_RADIUS_RATIO):
    if not img_path or not os.path.exists(img_path):
        return None
    try:
        cut_path = build_circle_ojiringo(img_path, CUTOUT_CACHE_PATH, radius_ratio=radius_ratio)
        with open(cut_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    except Exception:
        ext = os.path.splitext(img_path)[1].lower()
        mime = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
        }.get(ext, "image/png")
        with open(img_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{b64}"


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
        padding: 26px 22px 22px 22px;
        text-align: center;
        margin-bottom: 18px;
        box-shadow: 0 10px 26px rgba(15, 44, 89, 0.09);
    }
    .brand-top-rule {
        display: inline-flex;
        align-items: center;
        gap: 10px;
        font-size: 0.82rem;
        font-weight: 700;
        letter-spacing: 0.22em;
        color: #1d4ed8;
        border-bottom: 1px solid #bfdbfe;
        padding-bottom: 6px;
        margin-bottom: 14px;
    }
    .ojiringo-avatar {
        object-fit: cover;
        background: transparent !important;
        border: none !important;
        outline: none !important;
        border-radius: 50% !important;
        filter: drop-shadow(0 8px 14px rgba(15, 44, 89, 0.22)) drop-shadow(0 2px 4px rgba(15, 23, 42, 0.14));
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
        font-size: 3.3rem;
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
        font-size: 2.05rem;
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
        font-size: 1.0rem;
        font-weight: 500;
        margin-top: 14px;
        margin-bottom: 0;
    }

    .scramble-box {
        background: #ffffff;
        border: 1.5px solid #1d4ed8;
        border-left: 6px solid #0f2c59;
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 18px;
        box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
    }
    .ad-banner {
        background: linear-gradient(90deg, #e0ecff 0%, #eff6ff 100%);
        border: 1px solid #93c5fd;
        border-left: 5px solid #1d4ed8;
        border-radius: 12px;
        padding: 14px 18px;
        color: #0f2c59;
        margin-bottom: 20px;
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
        border: 1.5px solid #e11d48;
        border-left: 6px solid #be123c;
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 18px;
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
    .winter-hub-badge {
        display: inline-block;
        background: #be123c;
        color: #ffffff !important;
        font-size: 0.8rem;
        font-weight: 700;
        padding: 4px 12px;
        border-radius: 999px;
        letter-spacing: 0.08em;
        margin-bottom: 8px;
    }
    .proxy-hub-box {
        background: linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%);
        border: 1.5px solid #d97706;
        border-left: 6px solid #b45309;
        border-radius: 14px;
        padding: 16px 20px;
        margin-bottom: 20px;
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
    .suggest-guide-box {
        background: #f0f9ff;
        border: 1px solid #7dd3fc;
        border-radius: 10px;
        padding: 10px 14px;
        margin: 8px 0 12px 0;
        font-size: 0.88rem;
        color: #0c4a6e;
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
    if OJIRINGO_URI:
        st.markdown(
            f"<img src='{OJIRINGO_URI}' class='ojiringo-avatar' style='width:{size}px; height:{size}px;' alt='おじリンゴ' />",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"<div style='display:flex; align-items:center; justify-content:center; font-size:{max(32, int(size*0.5))}px;'>🍎</div>",
            unsafe_allow_html=True,
        )


def is_valid_url(url_text):
    if not url_text:
        return False
    cleaned = url_text.strip()
    return cleaned.startswith("http://") or cleaned.startswith("https://")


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


def wrap_rakuten_affiliate(raw_rakuten_url):
    if RAKUTEN_AFF_ID.strip():
        aff_id = urllib.parse.quote(RAKUTEN_AFF_ID.strip())
        pc_encoded = urllib.parse.quote(raw_rakuten_url, safe="")
        return f"https://hb.afl.rakuten.co.jp/hgc/{aff_id}/?pc={pc_encoded}&m={pc_encoded}"
    return raw_rakuten_url


def generate_shop_links(query_text):
    encoded = urllib.parse.quote(query_text.strip())

    tag_part = f"&tag={urllib.parse.quote(AMAZON_TAG.strip())}" if AMAZON_TAG.strip() else ""
    amazon_url = f"https://www.amazon.co.jp/s?k={encoded}{tag_part}"

    raw_rakuten_search = f"https://search.rakuten.co.jp/search/mall/{encoded}/"
    rakuten_url = wrap_rakuten_affiliate(raw_rakuten_search)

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
        "jmty": jmty_url,
        "buyee": buyee_url,
        "ebay": ebay_url,
    }


def get_button_labels(category_label, mode_label):
    is_onsen = category_label == "♨️ 日帰り温泉 (Onsen)"
    if mode_label == "🇺🇸 Overseas Fans (English)":
        return {
            "buyee": "🌍 Buyee (Bid / Ship)",
            "ebay": "🇺🇸 eBay (Global Price)",
            "amazon": "🛒 Amazon JP (Check)",
            "rakuten": "🛍️ Rakuten (Check)",
            "jmty": "🤝 Local Listing",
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


def build_sns_share_text(title_val, category_choice, dest_val, gourmet_val, michinoeki_val, comment_val, mode_label):
    clean_t = (title_val or "").strip() or f"{category_choice} のお宝・立ち寄りメモ"
    lines = []
    if mode_label == "🇺🇸 Overseas Fans (English)":
        lines.append(f"🍎 Japan Spirit / Sharepile: {clean_t}")
        if dest_val:
            lines.append(f"📍 Area: {dest_val}")
        if gourmet_val:
            lines.append(f"🍜 Local Food: {gourmet_val}")
        if michinoeki_val:
            lines.append(f"🚏 Roadside Station: {michinoeki_val}")
        if comment_val.strip():
            lines.append(f"📝 Note: {comment_val.strip()}")
        lines.append("Check prices & sourcing links on Sharepile (PR).")
        lines.append("#JapanSpirit #Sharepile #TsubameSanjo #Onsen #JapanTravel")
    else:
        lines.append(f"🍎 しぇあぷる - Japan Spirit -：{clean_t}")
        if dest_val:
            lines.append(f"📍 行先・エリア：{dest_val}")
        if gourmet_val:
            lines.append(f"🍜 ご当地グルメ：{gourmet_val}")
        if michinoeki_val:
            lines.append(f"🚏 狙い目の道の駅：{michinoeki_val}")
        if comment_val.strip():
            lines.append(f"📝 旅メモ・推しポイント：{comment_val.strip()}")
        lines.append("お取り寄せ・宿予約・お宝チェックはこちらから！（PR）")
        lines.append("#しぇあぷる #JapanSpirit #おじリンゴ #温泉 #道の駅 #ご当地グルメ")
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


def build_default_items():
    furusato_tsubame = wrap_rakuten_affiliate(
        "https://search.rakuten.co.jp/search/mall/%E7%87%95%E4%B8%89%E6%9D%A1+%E3%81%B5%E3%82%8B%E3%81%95%E3%81%A8%E7%B4%8D%E7%A8%8E+%E5%B7%A5%E5%85%B7+%E5%8C%85%E4%B8%81/"
    )
    return [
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
            "title": "【一生モノの逸品】燕三条の聖地「ストックバスターズ（燕店・上越店）」デッドストック＆職人工具・刃物ハンティング",
            "comment": "燕三条のメーカー約150社が集結するファクトリーアウトレット！モデルチェンジ品やパッケージ変更品、B級品が驚きの価格で並ぶ聖地です。現地へ行けない方・海外ファンは下の楽天ふるさと納税やAmazon・Buyee・eBayから燕三条の名品をチェック！",
            "search_keyword": "燕三条 工具 包丁 ニッパー",
            "gourmet_name": "",
            "michinoeki_name": "",
            "source_url": "https://www.stockbusters.jp/",
            "affiliate_url": furusato_tsubame,
            "affiliate_label": "🎁 燕三条 ふるさと納税（工具・刃物）を見る",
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
            "title": "【一生モノの逸品】燕三条 鍛造ペグ・焚き火ギア＆職人包丁",
            "comment": "タフな金属加工技術が光るアウトドア＆キッチンアイテム。キャンプ好きにも料理好きにも刺さる鉄板キーワードです。",
            "search_keyword": "燕三条 鍛造ペグ 包丁",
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
            "title": "【カスタム・整備録】ハンターカブ CT125 / クロスカブ ツーリングキャリア＆マフラー",
            "comment": "道の駅めぐりや日帰り温泉ツーリングにぴったりな積載＆マフラーカスタム。人気パーツの在庫や相場をワンクリックで確認。",
            "search_keyword": "ハンターカブ CT125 キャリア マフラー",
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


# ==========================================
# 4. セッション状態初期化
# ==========================================
if "shared_items" not in st.session_state:
    st.session_state.shared_items = load_items()

for k, default_v in [
    ("title_input", ""),
    ("destination_select", "伊香保・草津（群馬）"),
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
]:
    if k not in st.session_state:
        st.session_state[k] = default_v


def apply_quick_preset(preset):
    st.session_state.category_select = preset["category"]
    st.session_state.title_input = preset["title"]
    st.session_state.last_auto_title = preset["title"]
    if preset.get("destination"):
        st.session_state.destination_select = preset["destination"]
        st.session_state.destination_custom = ""
    else:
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


# ==========================================
# 5. ヘッダー＆モード切替
# ==========================================
st.markdown(
    """
    <div class='brand-hero'>
        <div class='brand-top-rule'>◆ CURATION &amp; GLOBAL HUB ◆</div>
    """,
    unsafe_allow_html=True,
)
h_left, h_mid, h_right = st.columns([0.8, 4.4, 0.8])
with h_mid:
    c_icon, c_title = st.columns([1, 5])
    with c_icon:
        render_ojiringo(size=104)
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

st.markdown(
    """
        <p class='hero-subtitle'>〜 全国どこでも・どんなグルメでも。旅メモ・写真・お宝情報とショップ＆お取り寄せが交差する秘密基地 〜</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.markdown("<div class='scramble-box'>", unsafe_allow_html=True)
st.markdown("<h3 style='margin-top:0; color:#0f2c59;'>🚦 SCRAMBLE CROSSING / スクランブル交差点</h3>", unsafe_allow_html=True)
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

if global_mode == "🇯🇵 国内マニア向け (Japanese)":
    ojiringo_talk = "「おう、よく来たな！指定した地域に合わせてグルメ・道の駅・旅メモの例文まで自動で合うようにしてあるぞ。ニセコでもどこでも好きな場所を選んでみな！」"
    banner_main = "【全国拡張×地域連動メモ対応】選択・入力した行先に合わせて、ご当地グルメ・道の駅候補・旅メモの例文まで連動。宿検索・お取り寄せ・旅メモ共有をひとつに集約。"
    share_heading = "📥 情報交差点：地域連動サジェスト＆旅メモ・写真シェア"
    url_placeholder = "旅メモ・立ち寄り先のURL（https://... 地図・温泉・グルメページ等・任意）"
    btn_text = "🔥 「しぇあぷる」に投稿する"
elif global_mode == "🇺🇸 Overseas Fans (English)":
    ojiringo_talk = "\"Welcome! Pick a region like Niseko and see matching local dishes, roadside stations, and trip note examples right away!\""
    banner_main = "[REGION-LINKED & FLEXIBLE] Matching local dishes, roadside stations, and trip note examples update with your selected area."
    share_heading = "📥 SCRAMBLE HUB: REGION-LINKED PRESETS & TRIP NOTES"
    url_placeholder = "Travel bookmark / spot URL (https://... optional)"
    btn_text = "🚀 POST to Sharepile"
else:
    ojiringo_talk = "「選んだエリアや地名に合わせて、グルメも道の駅も旅メモの一言もピタッと揃うようにしたぞ！さあ、どこへ行く？」"
    banner_main = "[SCRAMBLE MODE] 地域連動の候補・旅メモ例と自由入力検索の両刀対応。旅メモ・写真共有と国内外のショップ・宿・お取り寄せ導線を連動できます。"
    share_heading = "📥 SCRAMBLE HUB / 地域連動＋自由入力＆旅メモ作成"
    url_placeholder = "旅メモ・共有URL（https://... 任意） / Spot URL (optional)"
    btn_text = "🌍 スクランブル投稿する"

configured_ids = sum(
    1
    for v in [
        AMAZON_TAG.strip(),
        RAKUTEN_AFF_ID.strip(),
        BUYEE_AFF_PREFIX.strip(),
        EBAY_CAMPID.strip(),
        PROXY_REQUEST_URL.strip(),
    ]
    if v
)

with st.sidebar:
    render_ojiringo(size=118)
    st.markdown("### おじリンゴ")
    st.markdown("<span translate='no'><strong>しぇあぷる - Japan Spirit -</strong></span>", unsafe_allow_html=True)
    if not OJIRINGO_URI:
        st.caption("※ sharepleフォルダに ojiringo.png または ojiringo.jpg を置くとイラストが表示されます")
    st.markdown(f"<div class='ojiringo-bubble'>{ojiringo_talk}</div>", unsafe_allow_html=True)
    st.markdown("---")
    st.write(f"**現在モード:**\n{global_mode}")
    st.caption(f"🔌 収益ID・窓口設定済み：{configured_ids} / 5 項目（コード上部で一括管理）")
    st.markdown("---")
    st.markdown(
        """
        <div class='ad-entry-box'>
            <div class='ad-entry-title'>💰 収益化4本柱</div>
            <p class='ad-entry-desc'>1. Amazon・楽天・ふるさと納税<br>2. 温泉・スキー・燕三条 宿予約導線<br>3. Buyee・eBay 越境ECリンク<br>4. 海外ファン向け代理購入・探索窓口</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown(
    f"""
    <div class='ad-banner'>
        <strong>ℹ️ {banner_main}</strong><br>
        <span style='font-size:0.85rem; color:#1e3a8a;'>※旅先での写真や立ち寄りURLメモを添えると情報交差点として育ちます。メディア未設定枠はおじリンゴの関連ショップ・お取り寄せ・宿予約・転送入口として活用します。（PR）</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# 6. 情報交差点・投稿エリア（地域連動サジェスト＋地域連動メモ＋旅メモ＆写真）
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

    st.markdown("---")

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
            list(CATEGORY_STYLES.keys()),
            key="category_select",
        )

    is_trip_cat = CATEGORY_STYLES.get(category_choice, {}).get("is_trip", False)

    if is_trip_cat:
        st.markdown(
            "<div class='onsen-trip-badge'>🧭 地域連動アシスト：行先やB級グルメを選ぶと、連動する道の駅候補と、その地域に合う旅メモの一言例を自動で提案します。</div>",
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
                "📍 好きな行先・温泉地・市町村を自由入力（全国OK）",
                key="destination_custom",
                placeholder="例：ニセコ、草津、登別、高山、道後 など",
            )

        active_dest = dest_custom_val.strip() or (dest_choice if dest_choice != "自由入力のみ（全国どこでもOK）" else "")
        suggestions = get_suggestions_for_destination(active_dest)
        current_gourmet_val = st.session_state.get("gourmet_input", "").strip()
        linked_michinoeki_list = get_michinoeki_for_gourmet(current_gourmet_val, suggestions["michinoeki"])

        guide_sub = (
            f"グルメ「<strong>{current_gourmet_val}</strong>」に連動する道の駅・スポット候補を表示中（自由入力もOK）！"
            if current_gourmet_val
            else f"エリア「<strong>{active_dest or '自由入力モード'}</strong>」の候補を表示中（辞書外の地名・グルメもそのまま検索可能）！"
        )
        st.markdown(
            f"<div class='suggest-guide-box'><strong>🍎 おじリンゴの地域連動サジェスト</strong>：{guide_sub}</div>",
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
                "🍜 ご当地グルメ（候補選択または自由入力・お取り寄せ検索＆道の駅連動）",
                key="gourmet_input",
                placeholder="例：ジンギスカン・海鮮、もつ煮、へぎそば など",
            )
        with o_right:
            st.text_input(
                "🚏 狙い目の道の駅・立ち寄りスポット（候補選択または自由入力）",
                key="michinoeki_input",
                placeholder="例：道の駅 ニセコビュープラザ や任意のスポット名",
            )

        g_now_for_bar = st.session_state.get("gourmet_input", "").strip()
        m_now_for_bar = st.session_state.get("michinoeki_input", "").strip()
        dyn_links = generate_travel_and_spot_links(active_dest, g_now_for_bar, m_now_for_bar)
        st.caption(f"🌐 自由入力＆エリア連動ダイレクト検索（対象：{dyn_links['area_label']} / {dyn_links['spot_label']}）：")
        dl1, dl2, dl3, dl4 = st.columns(4)
        with dl1:
            st.link_button(f"🏨 「{dyn_links['area_label'][:12]}」の宿・温泉", dyn_links["hotel_url"], use_container_width=True)
        with dl2:
            st.link_button(f"🚏 「{dyn_links['spot_label'][:12]}」を地図検索", dyn_links["michinoeki_search_url"], use_container_width=True)
        with dl3:
            st.link_button(f"🍜 「{dyn_links['food_label'][:12]}」楽天通販", dyn_links["food_rakuten_url"], use_container_width=True)
        with dl4:
            st.link_button(f"🛒 「{dyn_links['food_label'][:12]}」Amazon通販", dyn_links["food_amazon_url"], use_container_width=True)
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

    # 指定地域に合う旅メモの一言例をワンクリックで反映できるボタン
    dest_c_memo = st.session_state.get("destination_custom", "").strip()
    dest_s_memo = st.session_state.get("destination_select", "").strip()
    active_dest_memo = dest_c_memo or (dest_s_memo if dest_s_memo != "自由入力のみ（全国どこでもOK）" else "")
    regional_memo_example = get_suggestions_for_destination(active_dest_memo)["sample_memo"]

    m_lbl_col, m_btn_col = st.columns([3.5, 1.5])
    with m_lbl_col:
        st.caption(f"💡 地域連動メモ例（{active_dest_memo or '汎用'}）：{regional_memo_example}")
    with m_btn_col:
        if st.button("🍎 この地域の一言例を反映", key="apply_regional_memo_btn", use_container_width=True):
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
        q_labels = get_button_labels(category_choice, global_mode)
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

    with st.expander("📣 アフィリエイト個別直リンク＆SNS・動画シェア文メーカー（ステップ3）", expanded=False):
        a_left, a_right = st.columns([3, 2])
        with a_left:
            st.text_input(
                "自分のアフィリエイトURL・推し直リンク（任意）",
                key="affiliate_url_input",
                placeholder="例：https://amzn.to/... や https://hb.afl.rakuten.co.jp/... など",
            )
        with a_right:
            st.text_input(
                "直リンクのボタン名（任意）",
                key="affiliate_label_input",
                placeholder="例：🎯 おじリンゴ特選リンク",
            )
        st.caption("📱 YouTube / TikTok / X / Instagram 等に投稿する際の紹介文テンプレート（そのままコピーして使えます）：")
        sns_draft = build_sns_share_text(
            title_val=title_val,
            category_choice=category_choice,
            dest_val=active_dest_kw,
            gourmet_val=gourmet_now,
            michinoeki_val=michinoeki_now,
            comment_val=comment_now,
            mode_label=global_mode,
        )
        st.code(sns_draft, language="text")

    st.caption("※写真・動画なしでも「おじリンゴの関連広告・お取り寄せ入口」として登録できます。旅メモURLはあとで見返すしおりとして自由に使えます。")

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

st.markdown("---")

# ==========================================
# 7. おじリンゴ特選イチオシ枠（冬遠征＆ストックバスターズ収益ハブ）
# ==========================================
st.header("🌟 おじリンゴの特選ピックアップ（冬シーズン＆高単価ハブ）")

winter_gourmet_links = generate_shop_links("ご当地グルメ もつ煮 へぎそば 焼きまんじゅう お取り寄せ")
winter_gear_links = generate_shop_links("ルーフボックス スキー キャリア スタッドレス")
tsubame_links = generate_shop_links("燕三条 工具 包丁 ニッパー")
furusato_url = wrap_rakuten_affiliate(
    "https://search.rakuten.co.jp/search/mall/%E7%87%95%E4%B8%89%E6%9D%A1+%E3%81%B5%E3%82%8B%E3%81%95%E3%81%A8%E7%B4%8D%E7%A8%8E+%E5%B7%A5%E5%85%B7+%E5%8C%85%E4%B8%81/"
)

st.markdown(
    """
    <div class='winter-hub-box'>
        <span class='winter-hub-badge'>❄️ WINTER PRIORITY / 冬シーズン収益導線</span>
        <h4 style='margin:4px 0 8px 0; color:#881337;'>♨️ 冬の温泉・スキー遠征 × 道の駅＆ご当地グルメお取り寄せ・冬装備ハブ</h4>
        <p style='margin:0; font-size:0.92rem; color:#4c0519;'>
            寒さが本格化するこれからの時期に需要が高まる<strong>「温泉・スキー宿の予約」</strong>、<strong>「帰りに立ち寄る道の駅＆ご当地B級グルメのお取り寄せ」</strong>、
            <strong>「雪道・車中泊を支えるSUV冬装備」</strong>へすぐ移動できる冬シーズン優先の導線です。
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

wh1, wh2, wh3, wh4 = st.columns(4)
with wh1:
    st.link_button("♨️ 冬の温泉・スキー宿を探す", WINTER_ONSEN_TRAVEL_URL, type="primary", use_container_width=True)
with wh2:
    st.link_button("🍜 ご当地グルメをお取り寄せ", winter_gourmet_links["rakuten"], use_container_width=True)
with wh3:
    st.link_button("🛒 グルメ通販（Amazon）", winter_gourmet_links["amazon"], use_container_width=True)
with wh4:
    st.link_button("🚗 スキー＆冬装備を探す", winter_gear_links["amazon"], use_container_width=True)

st.markdown(
    """
    <div class='featured-hub-box'>
        <span class='featured-hub-badge'>★ FEATURED ROUTE / 集客フック × 収益出口 ★</span>
        <h4 style='margin:4px 0 8px 0; color:#0f2c59;'>🛠️ 燕三条ファクトリーアウトレット「ストックバスターズ」× 職人工具・刃物・温泉遠征ハブ</h4>
        <p style='margin:0; font-size:0.92rem; color:#1e293b;'>
            燕三条メーカー約150社のデッドストック＆B級品が集まる聖地『ストックバスターズ（燕店・上越店）』を起点に、
            <strong>遠方＆海外ファン向けの「ふるさと納税・通販・Buyee」</strong>と、<strong>現地遠征組向けの「弥彦・燕三条 温泉宿予約」</strong>へ直結する収益ハブです。
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

fh1, fh2, fh3, fh4 = st.columns(4)
with fh1:
    st.link_button("🎁 燕三条 ふるさと納税（楽天）", furusato_url, type="primary", use_container_width=True)
with fh2:
    st.link_button("♨️ 燕三条・弥彦の宿（楽天トラベル）", RAKUTEN_TRAVEL_AFF_URL, use_container_width=True)
with fh3:
    st.link_button("🛒 燕三条 工具・包丁（Amazon）", tsubame_links["amazon"], use_container_width=True)
with fh4:
    st.link_button("🌍 Buyeeで海外発送・検索", tsubame_links["buyee"], use_container_width=True)

if global_mode in ["🇺🇸 Overseas Fans (English)", "🌍 SCRAMBLE MODE (国内×海外 融合)"]:
    st.markdown(
        """
        <div class='proxy-hub-box'>
            <h4 style='margin:0 0 6px 0; color:#92400e;'>📦 JAPAN PROXY SOURCING / 海外ファン向け「日本のお宝・代理購入＆探索リクエスト」</h4>
            <p style='margin:0; font-size:0.9rem; color:#451a03;'>
                Looking for rare Tsubame-Sanjo outlet tools (Stock Busters), JDM/USDM accessories, or local Jimoty items not listed overseas?
                Send a sourcing request or search directly via Buyee &amp; eBay!
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    px1, px2, px3 = st.columns(3)
    with px1:
        if is_valid_url(PROXY_REQUEST_URL):
            st.link_button("✉️ Request Proxy Sourcing (代理購入相談)", PROXY_REQUEST_URL, type="primary", use_container_width=True)
        else:
            st.link_button("🔍 Search Tsubame Tools on Buyee", tsubame_links["buyee"], type="primary", use_container_width=True)
    with px2:
        st.link_button("🇺🇸 Compare Prices on eBay", tsubame_links["ebay"], use_container_width=True)
    with px3:
        st.link_button("🤝 Browse Local Jimoty Deals", tsubame_links["jmty"], use_container_width=True)

st.markdown("---")

# ==========================================
# 8. 一覧表示（旅メモ・写真シェア＆収益導線）
# ==========================================
st.header("💎 集約されたお宝＆旅メモデータベース")

f1, f2, f3 = st.columns([3, 1, 1])
with f1:
    selected_filter = st.selectbox(
        "ジャンルで絞り込む",
        ["すべて表示"] + list(CATEGORY_STYLES.keys()),
    )
with f2:
    st.write("")
    st.write("")
    if st.button("🔄 表示更新", use_container_width=True):
        with st.spinner("更新中..."):
            time.sleep(0.3)
        st.rerun()
with f3:
    st.write("")
    st.write("")
    if st.button("✨ 初期サンプル復元", use_container_width=True, help="冬シーズン優先順（全19件）のお手本お宝データを再読み込みします"):
        st.session_state.shared_items = build_default_items()
        save_items(st.session_state.shared_items)
        st.rerun()

all_badges = [v["badge"] for v in CATEGORY_STYLES.values()] + ["【マニア厳選】"]

for idx, item in enumerate(list(st.session_state.shared_items)):
    item_cat = normalize_category_label(item.get("category"))
    if selected_filter != "すべて表示" and item_cat != selected_filter:
        continue

    raw_query = item.get("search_keyword", "").strip()
    if not raw_query:
        raw_query = item.get("title", "")
        for b in all_badges:
            raw_query = raw_query.replace(b, "")
        raw_query = raw_query.strip() or item_cat

    links = generate_shop_links(raw_query)
    btn_labels = get_button_labels(item_cat, global_mode)
    style = CATEGORY_STYLES.get(item_cat, {"accent": "#1d4ed8"})
    aff_url = item.get("affiliate_url", "").strip()
    aff_label = item.get("affiliate_label", "").strip() or "🎯 おじリンゴ特選リンク"
    src_url = item.get("source_url", "").strip()
    gourmet_txt = item.get("gourmet_name", "").strip()
    michinoeki_txt = item.get("michinoeki_name", "").strip()

    with st.container(border=True):
        top_l, top_r = st.columns([5, 1])
        with top_l:
            st.caption(f"{item_cat}")
        with top_r:
            if st.button("削除", key=f"del_{idx}", use_container_width=True):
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
                st.markdown("<div class='travel-log-badge'>🎬 現地ムービーシェア</div>", unsafe_allow_html=True)
                st.video(vid_p)
            elif m_type == "photo" and is_valid_file(img_p):
                st.markdown("<div class='travel-log-badge'>📷 旅先・お宝フォトシェア</div>", unsafe_allow_html=True)
                st.image(img_p, use_container_width=True)
            else:
                ad_c1, ad_c2 = st.columns([1, 2.4])
                with ad_c1:
                    render_ojiringo(size=72)
                with ad_c2:
                    entry_heading = (
                        "🍜 おじリンゴのお取り寄せ＆立ち寄り入口"
                        if item_cat == "♨️ 日帰り温泉 (Onsen)"
                        else "🔗 おじリンゴの関連広告入口"
                    )
                    st.markdown(
                        f"""
                        <div class='ad-entry-box' style='border-color:{style["accent"]};'>
                            <div class='ad-entry-title' style='color:{style["accent"]};'>{entry_heading}</div>
                            <p class='ad-entry-desc'>「<strong>{raw_query}</strong>」の関連ショップ・お取り寄せ・転送リンクへ下のボタンから移動できます。</p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        with right_col:
            st.subheader(item.get("title", "無題アイテム"))
            if gourmet_txt or michinoeki_txt:
                badge_parts = []
                if gourmet_txt:
                    badge_parts.append(f"🍜 ご当地グルメ：{gourmet_txt}")
                if michinoeki_txt:
                    badge_parts.append(f"🚏 狙い目の道の駅・スポット：{michinoeki_txt}")
                st.markdown(
                    f"<div class='onsen-trip-badge'>{' ｜ '.join(badge_parts)}</div>",
                    unsafe_allow_html=True,
                )
            st.write(item.get("comment", ""))
            extra_btn_cols = []
            if is_valid_url(aff_url):
                extra_btn_cols.append(("aff", aff_label, aff_url))
            if is_valid_url(src_url):
                extra_btn_cols.append(("src", "🔗 旅メモ・立ち寄り先を開く", src_url))
            if extra_btn_cols:
                ecols = st.columns(len(extra_btn_cols))
                for i_e, (kind_e, lbl_e, url_e) in enumerate(extra_btn_cols):
                    with ecols[i_e]:
                        st.link_button(lbl_e, url_e, type="primary" if kind_e == "aff" else "secondary")

        if global_mode == "🇺🇸 Overseas Fans (English)":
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

        st.markdown(
            "<div class='pr-disclosure-note'>※外部ショップ・お取り寄せ・転送リンクにはアフィリエイトまたは検索導線が含まれる場合があります（PR）。</div>",
            unsafe_allow_html=True,
        )

st.markdown(
    """
    <div class='footer-box'>
        🍎 <strong><span translate='no'>しぇあぷる - Japan Spirit -</span></strong> ｜ 旅メモ・写真・お宝情報と国内外のショップ＆お取り寄せが交差する情報交差点<br>
        <span style='font-size:0.78rem; color:#64748b;'>※「しぇあぷる - Japan Spirit -」はAmazonアソシエイト・プログラムおよび各種アフィリエイト／ショップ検索導線を活用しています（PR）。</span>
    </div>
    """,
    unsafe_allow_html=True,
)