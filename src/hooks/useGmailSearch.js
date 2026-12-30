import { useCallback, useEffect, useState } from 'react';

/**
 * Debounced search input controller for synchronized Gmail inbox & draft queries.
 */
export function useGmailSearch({ initialValue = '', delayMs = 300, onDebouncedChange } = {}) {
  const [inputValue, setInputValue] = useState(initialValue);
  const [debouncedValue, setDebouncedValue] = useState(initialValue);

  useEffect(() => {
    setInputValue(initialValue);
  }, [initialValue]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedValue(inputValue);
      if (typeof onDebouncedChange === 'function') {
        onDebouncedChange(inputValue);
      }
    }, delayMs);
    return () => clearTimeout(timer);
  }, [inputValue, delayMs, onDebouncedChange]);

  const clear = useCallback(() => {
    setInputValue('');
    setDebouncedValue('');
    if (typeof onDebouncedChange === 'function') {
      onDebouncedChange('');
    }
  }, [onDebouncedChange]);

  return {
    inputValue,
    debouncedValue,
    setInputValue,
    clear,
  };
}

export default useGmailSearch;
