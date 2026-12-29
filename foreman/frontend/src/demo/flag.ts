/// <reference types="vite/client" />
// Build-time switch (VITE_DEMO_MODE=true). When on, the app replays a recorded run of the real
// backend (src/demo/recording.json) instead of calling an API, so it works with nothing behind it.
export const DEMO_MODE = import.meta.env.VITE_DEMO_MODE === 'true'
