"""Every message the server can show, in Turkish and English."""

TEXTS = {
    "budget": ("Çağrı sınırı doldu ({limit}).", "The model call limit was reached ({limit})."),
    "not_allowed": ("İzin yok.", "Not allowed."),
    "too_large": ("Gönderilen veri çok büyük.", "The data sent is too large."),
    "invalid": ("Girilen bilgi eksik ya da hatalı.", "Something in the form is missing or wrong."),
    "too_many_pages": ("Belge çok uzun; sınır {limit} sayfa.", "The document is too long; the limit is {limit} pages."),
    "setting_url": ("{name} http ya da https adresi olmalı.", "{name} must be an http or https address."),
    "model_unreachable": (
        "Model sunucusuna ulaşılamadı: {url}. Sunucu açık mı, LLM_BASE_URL doğru mu?",
        "The model server could not be reached: {url}. Is it running, and is LLM_BASE_URL correct?",
    ),
    "model_slow": (
        "Model {seconds} saniyede bitiremedi. LLM_TIMEOUT_SECONDS değerini büyüt ya da daha hızlı bir model kullan.",
        "The model did not finish in {seconds} seconds. Raise LLM_TIMEOUT_SECONDS or use a faster model.",
    ),
    "model_http": ("Model sunucusu hata döndü: {detail}", "The model server returned an error: {detail}"),
    "model_shape": (
        "Model sunucusunun cevabı beklenen biçimde değil.",
        "The model server's answer was not in the expected form.",
    ),
    "model_cut": (
        "Model cevabı bitiremedi. Yeniden dene; sürerse MAX_ANSWER_TOKENS değerini büyüt.",
        "The model did not finish its answer. Try again; if it goes on, raise MAX_ANSWER_TOKENS.",
    ),
    "search_limit": ("OpenAlex'in günlük arama sınırı doldu.", "The daily OpenAlex search limit was reached."),
    "search_failed": ("OpenAlex cevap vermedi ({detail}).", "OpenAlex did not answer ({detail})."),
    "setting": ("{name} sıfırdan büyük bir sayı olmalı: {value}", "{name} must be a number above zero: {value}"),
    "empty": ("Model boş cevap verdi.", "The model gave an empty answer."),
    "not_found": ("Bu kayıt artık yok.", "This item no longer exists."),
    "encoding": ("{name} okunamadı. Dosyayı UTF-8 olarak kaydet.", "{name} could not be read. Save it as UTF-8."),
    "file_type": ("Yalnız PDF, TXT ve MD dosyası eklenebilir.", "Only PDF, TXT and MD files can be added."),
    "file_size": ("Dosya çok büyük; sınır {limit} MB.", "The file is too large; the limit is {limit} MB."),
    "unreadable": ("{name} okunamadı; dosya bozuk ya da şifreli.", "{name} could not be read; damaged or encrypted."),
    "no_text": (
        "{name} içinde metin yok. Taranmış bir belge olabilir.",
        "{name} holds no text. It may be a scanned document.",
    ),
    "unexpected": ("Beklenmeyen hata: {name}", "Unexpected error: {name}"),
    "stopped": ("Durduruldu.", "Stopped."),
    "interrupted": ("Uygulama kapandığı için yarıda kaldı.", "Cut short because the app was closed."),
    "always_active": ("{name} her zaman görevde; kapatılamaz.", "{name} is always on duty and cannot be switched off."),
    "already_decided": ("Buna zaten karar verildi.", "This was already decided."),
    "busy": ("Bu iş zaten sürüyor.", "This is already running."),
    "crew_busy": (
        "Ekip şu an çalışıyor. Önce işi durdur ya da bitmesini bekle.",
        "The crew is working. Stop the job or wait for it first.",
    ),
    "over": ("Toplantı bitti; not eklenemez.", "The meeting is over; no note can be added."),
    "no_members": ("Toplantı için en az iki ajan seç.", "Choose at least two agents for a meeting."),
    "no_tasks": ("Odak için önce açık bir iş ekle.", "Add an open task first to pick a focus."),
    "own_task": (
        "Bu iş sana ait; bir ajana vermek için sahibini değiştir.",
        "This task is yours; give it to an agent.",
    ),
    "number": (
        "Dayanağı görülmeyen sayı: {numbers}. Kullanmadan önce kontrol et.",
        "Numbers without visible support: {numbers}. Check them before use.",
    ),
    "unknown_source": ("Olmayan kaynak numarası: {numbers}", "Source numbers that do not exist: {numbers}"),
    "approved_note": ("Karar: {title} Onaylandı.", "Decision: {title} Approved."),
    "rejected_note": ("Karar: {title} Reddedildi.", "Decision: {title} Rejected."),
    "not_reviewed": (
        "Değerlendirme yapılamadı; metni kendin kontrol et.",
        "The review could not be done; check the text yourself.",
    ),
    "uncited": ("Kaynaklar bulundu ama cevapta hiçbiri gösterilmedi.", "Sources were found but none is cited."),
}


class Message(str):
    """A Turkish string that also knows its English version."""

    en: str

    def __new__(cls, key: str, **values):
        """A value can itself be a pair of texts, such as the name of an agent."""
        turkish, english = (
            text.format(
                **{name: value[language] if isinstance(value, dict) else value for name, value in values.items()}
            )
            for language, text in zip(("tr", "en"), TEXTS[key], strict=True)
        )
        message = super().__new__(cls, turkish)
        message.en = english
        return message

    def both(self) -> dict[str, str]:
        return {"tr": str(self), "en": self.en}


class AppError(Exception):
    """An error that is written for the person using the page."""

    def __init__(self, key: str, **values):
        self.message = Message(key, **values)
        super().__init__(self.message)


class NotFound(AppError):
    pass


class Stopped(AppError):
    """The user stopped the run. This is not a failure."""
