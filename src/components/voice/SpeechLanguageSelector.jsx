export default function SpeechLanguageSelector({
  languages = [],
  value = 'en-US',
  onChange,
  disabled = false,
}) {
  return (
    <div>
      <label
        htmlFor="voice-language-select"
        className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
      >
        Spoken &amp; Output Language
      </label>
      <select
        id="voice-language-select"
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 w-full rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 text-sm text-[var(--color-text)]"
      >
        {languages.map((lang) => (
          <option key={lang.code} value={lang.code}>
            {lang.name} — {lang.native_name} ({lang.code})
          </option>
        ))}
      </select>
      <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">
        Regional voice recognition quality and availability vary by browser and OS speech engine.
      </p>
    </div>
  );
}
