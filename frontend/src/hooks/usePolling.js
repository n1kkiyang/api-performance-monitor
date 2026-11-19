import { useEffect } from 'react'

// Run `callback` right away, then again every `intervalMs` milliseconds.
// Stops automatically when the component disappears from the page.
//
// Wrap `callback` in useCallback: whenever it changes (e.g. the user picks
// a different time range), it runs immediately and the timer restarts.
export function usePolling(callback, intervalMs) {
  useEffect(() => {
    callback()
    const id = setInterval(callback, intervalMs)
    return () => clearInterval(id) // cleanup: stop the timer
  }, [callback, intervalMs])
}
