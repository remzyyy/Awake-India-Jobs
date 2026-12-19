// Country + language preference, and whole-site translation via the Google Translate website widget.
// Entry: [country code, label in its own language, label in English, Google Translate language code]
export const LOCALES = [
  ['IN', 'India (English)', 'India (English)', 'en'],
  ['IN', 'भारत (हिन्दी)', 'India (Hindi)', 'hi'],
  ['IN', 'ভারত (বাংলা)', 'India (Bengali)', 'bn'],
  ['IN', 'भारत (मराठी)', 'India (Marathi)', 'mr'],
  ['IN', 'இந்தியா (தமிழ்)', 'India (Tamil)', 'ta'],
  ['IN', 'భారతదేశం (తెలుగు)', 'India (Telugu)', 'te'],
  ['IN', 'ભારત (ગુજરાતી)', 'India (Gujarati)', 'gu'],
  ['IN', 'ಭಾರತ (ಕನ್ನಡ)', 'India (Kannada)', 'kn'],
  ['IN', 'ഇന്ത്യ (മലയാളം)', 'India (Malayalam)', 'ml'],
  ['IN', 'ਭਾਰਤ (ਪੰਜਾਬੀ)', 'India (Punjabi)', 'pa'],
  ['IN', 'ଭାରତ (ଓଡ଼ିଆ)', 'India (Odia)', 'or'],
  ['IN', 'ভাৰত (অসমীয়া)', 'India (Assamese)', 'as'],
  ['IN', 'ہندوستان (اردو)', 'India (Urdu)', 'ur'],
  ['AE', 'الإمارات العربية المتحدة (العربية)', 'United Arab Emirates (Arabic)', 'ar'],
  ['AE', 'United Arab Emirates (English)', 'United Arab Emirates (English)', 'en'],
  ['AR', 'Argentina (español)', 'Argentina (Spanish)', 'es'],
  ['AT', 'Österreich (Deutsch)', 'Austria (German)', 'de'],
  ['AU', 'Australia (English)', 'Australia (English)', 'en'],
  ['BD', 'বাংলাদেশ (বাংলা)', 'Bangladesh (Bengali)', 'bn'],
  ['BE', 'Belgique (français)', 'Belgium (French)', 'fr'],
  ['BE', 'België (Nederlands)', 'Belgium (Dutch)', 'nl'],
  ['BR', 'Brasil (português)', 'Brazil (Portuguese)', 'pt'],
  ['CA', 'Canada (English)', 'Canada (English)', 'en'],
  ['CA', 'Canada (français)', 'Canada (French)', 'fr'],
  ['CN', '中国 (简体中文)', 'China (Simplified Chinese)', 'zh-CN'],
  ['DE', 'Deutschland (Deutsch)', 'Germany (German)', 'de'],
  ['EG', 'مصر (العربية)', 'Egypt (Arabic)', 'ar'],
  ['ES', 'España (español)', 'Spain (Spanish)', 'es'],
  ['FI', 'Suomi (suomi)', 'Finland (Finnish)', 'fi'],
  ['FI', 'Finland (svenska)', 'Finland (Swedish)', 'sv'],
  ['FR', 'France (français)', 'France (French)', 'fr'],
  ['GB', 'United Kingdom (English)', 'United Kingdom (English)', 'en'],
  ['GR', 'Ελλάδα (Ελληνικά)', 'Greece (Greek)', 'el'],
  ['HK', '中國香港特別行政區 (中文)', 'Hong Kong SAR China (Chinese)', 'zh-TW'],
  ['ID', 'Indonesia (Bahasa Indonesia)', 'Indonesia (Indonesian)', 'id'],
  ['IT', 'Italia (italiano)', 'Italy (Italian)', 'it'],
  ['JP', '日本 (日本語)', 'Japan (Japanese)', 'ja'],
  ['KR', '대한민국 (한국어)', 'South Korea (Korean)', 'ko'],
  ['KW', 'الكويت (العربية)', 'Kuwait (Arabic)', 'ar'],
  ['MX', 'México (español)', 'Mexico (Spanish)', 'es'],
  ['MY', 'Malaysia (Bahasa Melayu)', 'Malaysia (Malay)', 'ms'],
  ['NL', 'Nederland (Nederlands)', 'Netherlands (Dutch)', 'nl'],
  ['NP', 'नेपाल (नेपाली)', 'Nepal (Nepali)', 'ne'],
  ['OM', 'عُمان (العربية)', 'Oman (Arabic)', 'ar'],
  ['PH', 'Philippines (English)', 'Philippines (English)', 'en'],
  ['PK', 'Pakistan (English)', 'Pakistan (English)', 'en'],
  ['PK', 'پاکستان (اردو)', 'Pakistan (Urdu)', 'ur'],
  ['PL', 'Polska (polski)', 'Poland (Polish)', 'pl'],
  ['PL', 'Польща (українська)', 'Poland (Ukrainian)', 'uk'],
  ['PT', 'Portugal (português)', 'Portugal (Portuguese)', 'pt'],
  ['QA', 'قطر (العربية)', 'Qatar (Arabic)', 'ar'],
  ['RU', 'Россия (русский)', 'Russia (Russian)', 'ru'],
  ['SA', 'المملكة العربية السعودية (العربية)', 'Saudi Arabia (Arabic)', 'ar'],
  ['SE', 'Sverige (svenska)', 'Sweden (Swedish)', 'sv'],
  ['SG', 'Singapore (English)', 'Singapore (English)', 'en'],
  ['LK', 'ශ්‍රී ලංකාව (සිංහල)', 'Sri Lanka (Sinhala)', 'si'],
  ['TH', 'ประเทศไทย (ไทย)', 'Thailand (Thai)', 'th'],
  ['TR', 'Türkiye (Türkçe)', 'Turkey (Turkish)', 'tr'],
  ['US', 'United States (English)', 'United States (English)', 'en'],
  ['US', 'Estados Unidos (español)', 'United States (Spanish)', 'es'],
  ['VN', 'Việt Nam (Tiếng Việt)', 'Vietnam (Vietnamese)', 'vi'],
]

const DEFAULT = { country: 'IN', lang: 'en' }

export function getLocale() {
  try { return { ...DEFAULT, ...JSON.parse(localStorage.getItem('locale') || '{}') } } catch { return DEFAULT }
}

export const findLocale = (l = getLocale()) => LOCALES.find(([c, , , g]) => c === l.country && g === l.lang) || LOCALES[0]

function setCookie(value) {
  const host = location.hostname
  const parts = value ? [`googtrans=${value}; path=/`] : ['googtrans=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT']
  for (const p of parts) {
    document.cookie = p
    if (host.includes('.')) { document.cookie = `${p}; domain=${host}`; document.cookie = `${p}; domain=.${host}` }
  }
}

// Save the choice and reload so the whole site comes up in that language.
export function setLocale(country, lang) {
  localStorage.setItem('locale', JSON.stringify({ country, lang }))
  setCookie(lang === 'en' ? '' : `/en/${lang}`)
  location.reload()
}

// Google Translate wraps text in <font> tags, which can make React's DOM updates throw.
// Tolerate nodes that were moved by the translator instead of crashing the page.
function patchDomForTranslator() {
  const remove = Node.prototype.removeChild
  Node.prototype.removeChild = function (child) {
    if (child.parentNode !== this) return child
    return remove.call(this, child)
  }
  const insert = Node.prototype.insertBefore
  Node.prototype.insertBefore = function (node, ref) {
    if (ref && ref.parentNode !== this) return insert.call(this, node, null)
    return insert.call(this, node, ref)
  }
}

export function initTranslation() {
  const { lang } = getLocale()
  document.documentElement.lang = lang
  if (lang === 'en') { setCookie(''); return }
  setCookie(`/en/${lang}`)
  patchDomForTranslator()
  const holder = document.createElement('div')
  holder.id = 'gt-el'
  holder.style.display = 'none'
  document.body.appendChild(holder)
  window.googleTranslateElementInit = () => {
    // eslint-disable-next-line no-undef
    new google.translate.TranslateElement({ pageLanguage: 'en', autoDisplay: false }, 'gt-el')
  }
  const s = document.createElement('script')
  s.src = 'https://translate.google.com/translate_a/element.js?cb=googleTranslateElementInit'
  s.async = true
  document.body.appendChild(s)
}
