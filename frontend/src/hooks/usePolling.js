import { useEffect, useRef } from 'react'

// Run `callback` right away, then again every `intervalMs` milliseconds.
// Stops automatically when the component disappears from the page.
export function usePolling(callback, intervalMs) {
  // Keep the latest callback in a ref so the timer always calls the
  // newest version without having to restart.
  const savedCallback = useRef(callback)
  useEffect(() => {
    savedCallback.current = callback
  })

  useEffect(() => {
    savedCallback.current()
    const id = setInterval(() => savedCallback.current(), intervalMs)
    return () => clearInterval(id) // cleanup: stop the timer
  }, [intervalMs])
}
