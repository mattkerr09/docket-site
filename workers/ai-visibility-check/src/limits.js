// The Workers runtime refuses an entry module that exports plain numbers, so they live here.
// README.md has the sum that keeps the worst month under $20.
export const MONTHLY_REQUEST_CAP = 900;
export const MAX_OUTPUT_TOKENS = 2000;
export const DAILY_LIMIT_PER_IP = 3;
