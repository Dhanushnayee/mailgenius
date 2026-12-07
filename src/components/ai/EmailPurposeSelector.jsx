import { useMemo } from 'react';
import {
  EMAIL_CATEGORY_GROUPS,
  EMAIL_GENERATION_CATEGORIES,
  getCategoryById,
} from '@/constants/emailGenerationCategories';
import { cn } from '@/utils/cn';

/**
 * Category group filter tabs + category selector for Phase 10 AI email generation.
 * Guides generation prompts without restricting users to rigid templates.
 */
export default function EmailPurposeSelector({
  selectedGroup,
  onSelectGroup,
  selectedCategory,
  onSelectCategory,
  disabled = false,
}) {
  const categoriesInGroup = useMemo(() => {
    if (!selectedGroup || selectedGroup === 'general') {
      return EMAIL_GENERATION_CATEGORIES.filter((item) => item.group === 'general');
    }
    return EMAIL_GENERATION_CATEGORIES.filter((item) => item.group === selectedGroup);
  }, [selectedGroup]);

  const activeCategory = getCategoryById(selectedCategory);

  const handleGroupClick = (groupId) => {
    onSelectGroup(groupId);
    const firstInGroup = EMAIL_GENERATION_CATEGORIES.find((item) => item.group === groupId);
    if (firstInGroup) {
      onSelectCategory(firstInGroup.id);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-neutral-900">Email Category</h3>
          <p className="text-xs text-neutral-500">
            Choose a scenario to guide the prompt, or stay on General Email for free-form instructions.
          </p>
        </div>
      </div>

      <div
        role="tablist"
        aria-label="Email category groups"
        className="flex flex-wrap gap-1.5 border-b border-neutral-200 pb-2.5"
      >
        {EMAIL_CATEGORY_GROUPS.map((group) => {
          const isActive = selectedGroup === group.id;
          return (
            <button
              key={group.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              disabled={disabled}
              onClick={() => handleGroupClick(group.id)}
              className={cn(
                'rounded-lg px-3 py-1.5 text-xs font-medium transition-colors',
                isActive
                  ? 'bg-primary-600 text-white shadow-xs'
                  : 'bg-neutral-100 text-neutral-700 hover:bg-neutral-200',
                disabled && 'cursor-not-allowed opacity-60',
              )}
            >
              {group.label}
            </button>
          );
        })}
      </div>

      {categoriesInGroup.length > 1 ? (
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {categoriesInGroup.map((cat) => {
            const isSelected = selectedCategory === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                disabled={disabled}
                aria-pressed={isSelected}
                onClick={() => onSelectCategory(cat.id)}
                className={cn(
                  'rounded-lg border px-3 py-2 text-left transition-all',
                  isSelected
                    ? 'border-primary-600 bg-primary-50/70 ring-1 ring-primary-600/20'
                    : 'border-neutral-200 bg-white hover:border-neutral-300 hover:bg-neutral-50',
                  disabled && 'cursor-not-allowed opacity-60',
                )}
              >
                <p
                  className={cn(
                    'text-xs font-semibold',
                    isSelected ? 'text-primary-800' : 'text-neutral-900',
                  )}
                >
                  {cat.label}
                </p>
                <p className="mt-0.5 line-clamp-2 text-[11px] text-neutral-500">
                  {cat.description}
                </p>
              </button>
            );
          })}
        </div>
      ) : (
        <div className="rounded-lg border border-neutral-200 bg-neutral-50 px-3 py-2 text-xs text-neutral-600">
          <span className="font-medium text-neutral-900">{activeCategory.label}:</span>{' '}
          {activeCategory.description}
        </div>
      )}
    </div>
  );
}
