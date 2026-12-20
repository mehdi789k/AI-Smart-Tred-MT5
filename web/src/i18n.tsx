import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

export type Locale = "fa" | "en";

const LANG_KEY = "ui_language";

const fa: Record<string, string> = {
  "app.name": "AI Smart Trade",
  "nav.overview": "نمای کلی",
  "nav.strategies": "استراتژیها",
  "nav.optimization": "بهینه‌سازی",
  "nav.models": "مدل‌ها",
  "nav.risk": "ریسک",
  "nav.logs": "لاگ‌ها",
  "nav.backups": "بکاپ",
  "nav.live": "گیت زنده",
  "nav.live_dashboard": "داشبورد زنده",
  "nav.scoring": "امتیاز",
  "nav.settings": "تنظیمات",
  "layout.menu": "منوی",
  "layout.logout": "خروج",
  "login.title": "ورود",
  "login.subtitle": "پنل کاغذی؛ بدون راز در فرانت.",
  "login.username": "کاربری",
  "login.password": "رمز",
  "login.submit": "ورود",
  "login.submitting": "در حال ورود…",
  "login.error": "ورود ناموفق بود",
  "overview.title": "نمای کلی",
  "overview.subtitle": "پوزیشن‌های باز، سفارش‌های اخیر و وضعیت ریسک. به‌روزرسانی هر ۱۵ ثانیه.",
  "overview.symbol": "نماد",
  "overview.all": "همه",
  "overview.date": "تاریخ",
  "overview.refresh": "به‌روزرسانی",
  "overview.day_start": "ارزش پایه روز",
  "overview.daily_peak": "سقف روز",
  "overview.total_peak": "سقف کل",
  "overview.open_positions": "پوزیشن باز",
  "overview.closed_pnl": "سود بسته‌شده",
  "overview.open_positions_title": "پوزیشن‌های باز",
  "overview.no_open_positions": "پوزیشن بازای این فیلترها نیست",
  "overview.recent_orders": "سفارش‌های اخیر",
  "overview.no_orders": "سفارش‌های این فیلترها نیست",
  "overview.time": "زمان",
  "overview.side": "سمت",
  "overview.volume": "حجم",
  "overview.entry": "ورود",
  "overview.bars": "کندل",
  "overview.candle_chart": "نمودار کندل",
  "overview.equity_curve": "منحنی سود/زیان",
  "overview.last_update": "آخرین به‌روزرسانی",
  "overview.status": "وضعیت",
  "overview.unknown_error": "خطای نامشخص",
  "settings.title": "تنظیمات",
  "settings.language": "زبان",
  "settings.language_hint": "زبان رابط کاربری را از منوی بالایی تغییر دهید.",
  "settings.symbol": "نماد",
  "settings.no_symbols": "نمادی وجود ندارد",
  "settings.fixed_volume": "حجم ثابت",
  "settings.risk_percent": "ریسک (٪)",
  "settings.session_start": "شروع سشن",
  "settings.session_end": "پایان سشن",
  "settings.allow_short": "short مجاز",
  "settings.save": "ذخیره",
  "settings.saving": "در حال ذخیره…",
  "settings.saved": "تنظیمات ذخیره شد",
  "settings.save_error": "ذخیره تنظیمات ناموفق بود",
  "settings.load_error": "خطای دریافت تنظیمات نماد",
  "settings.symbols_error": "خطای دریافت نمادها",
  "settings.enabled": "فعال",
  "settings.order_type": "نوع سفارش",
  "settings.market": "بازار",
  "settings.limit": "لیمیت",
  "settings.both": "هر دو",
  "settings.timeout_seconds": "مهلت (ثانیه)",
  "settings.break_even_trigger": "اکتصال سرانگشتی",
  "settings.break_even_amount": "مبلغ سرانگشتی",
  "settings.session_overnight": "سشن شبانه‌روزی",
  "settings.weekdays": "ایام هفته",
  "settings.max_hold_seconds": "حداکثر نگهداری (ثانیه)",
  "settings.contract_size": "اندازه قرارداد",
  "settings.volume_min": "حداقل حجم",
  "settings.volume_max": "حداکثر حجم",
  "settings.volume_step": "پله حجم",
  "settings.whitelist": "وایت لیست / نمادها",
  "settings.new_symbol": "نام نماد جدید",
  "settings.add_symbol": "افزودن به وایت لیست",
  "settings.delete_symbol": "حذف از وایت لیست",
  "settings.symbol_added": "نماد به وایت لیست اضافه شد",
  "settings.symbol_deleted": "نماد از وایت لیست حذف شد",
  "settings.add_error": "افزودن نماد ناموفق بود",
  "settings.delete_error": "حذف نماد ناموفق بود",
  "settings.update_error": "ذخیره تنظیمات ناموفق بود",
  "settings.weekday_0": "دوشنبه",
  "settings.weekday_1": "سه‌شنبه",
  "settings.weekday_2": "چهارشنبه",
  "settings.weekday_3": "پنجشنبه",
  "settings.weekday_4": "جمعه",
  "settings.weekday_5": "شنبه",
  "settings.weekday_6": "یکشنبه",
  "logs.title": "لاگ‌ها",
  "logs.search": "جستجو",
  "logs.placeholder": "جستجو در نماد/وضعیت/مبلغ…",
  "common.save": "ذخیره",
  "common.saving": "در حال ذخیره…",
  "common.saved": "ذخیره شد",
  "common.cancel": "انصراف",
  "common.delete": "حذف",
  "common.add": "افزودن",
  "common.edit": "ویرایش",
  "common.download": "دانلود",
  "common.upload": "آپلود",
  "common.refresh": "به‌روزرسانی",
  "common.loading": "در حال بارگذاری…",
  "common.error": "خطا",
  "common.success": "موفق",
};

const en: Record<string, string> = {
  "app.name": "AI Smart Trade",
  "nav.overview": "Overview",
  "nav.strategies": "Strategies",
  "nav.optimization": "Optimization",
  "nav.models": "Models",
  "nav.risk": "Risk",
  "nav.logs": "Logs",
  "nav.backups": "Backups",
  "nav.live": "Live Gate",
  "nav.live_dashboard": "Live Dashboard",
  "nav.scoring": "Scoring",
  "nav.settings": "Settings",
  "layout.menu": "Menu",
  "layout.logout": "Log out",
  "login.title": "Sign in",
  "login.subtitle": "Sandbox panel; no secrets in the frontend.",
  "login.username": "Username",
  "login.password": "Password",
  "login.submit": "Sign in",
  "login.submitting": "Signing in…",
  "login.error": "Sign-in failed",
  "overview.title": "Overview",
  "overview.subtitle": "Open positions, recent orders, and risk status. Refreshes every 15 seconds.",
  "overview.symbol": "Symbol",
  "overview.all": "All",
  "overview.date": "Date",
  "overview.refresh": "Refresh",
  "overview.day_start": "Day start value",
  "overview.daily_peak": "Daily peak",
  "overview.total_peak": "Total peak",
  "overview.open_positions": "Open positions",
  "overview.closed_pnl": "Closed PnL",
  "overview.open_positions_title": "Open positions",
  "overview.no_open_positions": "No open positions match these filters",
  "overview.recent_orders": "Recent orders",
  "overview.no_orders": "No orders match these filters",
  "overview.time": "Time",
  "overview.side": "Side",
  "overview.volume": "Volume",
  "overview.entry": "Entry",
  "overview.bars": "Bars",
  "overview.candle_chart": "Candlestick chart",
  "overview.equity_curve": "Equity curve",
  "overview.last_update": "Last update",
  "overview.status": "Status",
  "overview.unknown_error": "Unknown error",
  "settings.title": "Settings",
  "settings.language": "Language",
  "settings.language_hint": "Change the UI language from the top menu.",
  "settings.symbol": "Symbol",
  "settings.no_symbols": "No symbols",
  "settings.fixed_volume": "Fixed volume",
  "settings.risk_percent": "Risk (%)",
  "settings.session_start": "Session start",
  "settings.session_end": "Session end",
  "settings.allow_short": "Allow short",
  "settings.save": "Save",
  "settings.saving": "Saving…",
  "settings.saved": "Settings saved",
  "settings.save_error": "Failed to save settings",
  "settings.load_error": "Failed to load symbol settings",
  "settings.symbols_error": "Failed to load symbols",
  "settings.enabled": "Enabled",
  "settings.order_type": "Order type",
  "settings.market": "Market",
  "settings.limit": "Limit",
  "settings.both": "Both",
  "settings.timeout_seconds": "Timeout (seconds)",
  "settings.break_even_trigger": "Break-even trigger",
  "settings.break_even_amount": "Break-even amount",
  "settings.session_overnight": "Overnight session",
  "settings.weekdays": "Weekdays",
  "settings.max_hold_seconds": "Max hold (seconds)",
  "settings.contract_size": "Contract size",
  "settings.volume_min": "Min volume",
  "settings.volume_max": "Max volume",
  "settings.volume_step": "Volume step",
  "settings.whitelist": "Whitelist / symbols",
  "settings.new_symbol": "New symbol name",
  "settings.add_symbol": "Add to whitelist",
  "settings.delete_symbol": "Remove from whitelist",
  "settings.symbol_added": "Symbol added to whitelist",
  "settings.symbol_deleted": "Symbol removed from whitelist",
  "settings.add_error": "Failed to add symbol",
  "settings.delete_error": "Failed to remove symbol",
  "settings.update_error": "Failed to save settings",
  "settings.weekday_0": "Monday",
  "settings.weekday_1": "Tuesday",
  "settings.weekday_2": "Wednesday",
  "settings.weekday_3": "Thursday",
  "settings.weekday_4": "Friday",
  "settings.weekday_5": "Saturday",
  "settings.weekday_6": "Sunday",
  "logs.title": "Logs",
  "logs.search": "Search",
  "logs.placeholder": "Search symbol/status/amount…",
  "common.save": "Save",
  "common.saving": "Saving…",
  "common.saved": "Saved",
  "common.cancel": "Cancel",
  "common.delete": "Delete",
  "common.add": "Add",
  "common.edit": "Edit",
  "common.download": "Download",
  "common.upload": "Upload",
  "common.refresh": "Refresh",
  "common.loading": "Loading…",
  "common.error": "Error",
  "common.success": "Success",
};

type I18nValue = {
  locale: Locale;
  dir: "rtl" | "ltr";
  setLocale: (locale: Locale) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
};

const I18nContext = createContext<I18nValue | null>(null);

function translate(
  dictionary: Record<string, string>,
  fallback: Record<string, string>,
  key: string,
  vars?: Record<string, string | number>,
): string {
  const value = dictionary[key] ?? fallback[key] ?? key;
  if (!dictionary[key] && fallback[key] && import.meta.env.DEV) {
    console.warn(`i18n: missing "${key}" in active locale; using fallback`);
  }
  if (!vars) return value;
  return value.replaceAll(/\{(\w+)\}/g, (_match, name: string) =>
    String(vars[name] ?? `{${name}}`),
  );
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(() =>
    localStorage.getItem(LANG_KEY) === "en" ? "en" : "fa",
  );

  useEffect(() => {
    localStorage.setItem(LANG_KEY, locale);
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "fa" ? "rtl" : "ltr";
  }, [locale]);

  const value = useMemo<I18nValue>(() => {
    const dictionary = locale === "fa" ? fa : en;
    const fallback = fa;
    return {
      locale,
      dir: locale === "fa" ? "rtl" : "ltr",
      setLocale: setLocaleState,
      t: (key, vars) => translate(dictionary, fallback, key, vars),
    };
  }, [locale]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (!value) throw new Error("useI18n must be used within I18nProvider");
  return value;
}