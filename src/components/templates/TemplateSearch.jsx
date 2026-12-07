import { Input } from '../ui';

export default function TemplateSearch({
  value = '',
  onChange,
  placeholder = 'Search templates by name, subject, tags, or content...',
}) {
  return (
    <div className="min-w-[220px] flex-1">
      <Input
        type="search"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onClear={() => onChange('')}
        placeholder={placeholder}
        aria-label="Search email templates"
      />
    </div>
  );
}
