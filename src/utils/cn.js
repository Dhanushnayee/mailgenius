/**
 * Joins truthy class name strings cleanly without extra dependencies.
 */
export function cn(...classes) {
  return classes
    .flat(Infinity)
    .filter((value) => typeof value === 'string' && value.trim().length > 0)
    .join(' ');
}
