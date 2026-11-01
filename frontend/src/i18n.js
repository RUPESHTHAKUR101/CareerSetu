import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import as from './locales/as.json'
import en from './locales/en.json'

const KEY = 'cs_lang'

export function storedLang() {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'as' || v === 'en' ? v : null
  } catch {
    return null
  }
}

export function applyLang(lang) {
  document.documentElement.lang = lang
  document.documentElement.dataset.lang = lang
  try {
    localStorage.setItem(KEY, lang)
  } catch {
    /* private mode: the choice still applies for this visit */
  }
}

i18n.use(initReactI18next).init({
  resources: { as: { translation: as }, en: { translation: en } },
  lng: storedLang() || 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
})
applyLang(i18n.language)
i18n.on('languageChanged', applyLang)

export default i18n
