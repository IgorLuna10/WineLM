export class ApiError extends Error {
  status: number;
  code?: string;
  extras?: Record<string, unknown>;

  constructor(status: number, code?: string, message?: string, extras?: Record<string, unknown>) {
    super(message || `API ${status}`);
    this.status = status;
    this.code = code;
    this.extras = extras;
  }
}

export function friendlyError(e: unknown): string {
  if (e instanceof ApiError) {
    if (e.code === 'auth_required') {
      return 'Please sign in to continue.';
    }
    if (e.code === 'invalid_token') {
      return 'Your session expired. Please sign in again.';
    }
    if (e.code === 'device_already_claimed') {
      return 'This device was already linked to another account.';
    }
    switch (e.status) {
      case 413:
        return 'That photo is too large. Try a closer, smaller shot.';
      case 415:
        return 'That image format is not supported.';
      case 429:
        return "You're scanning too fast. Wait a minute and try again.";
      default:
        return 'Something went wrong on our side. Please try again.';
    }
  }
  if (
    e instanceof TypeError ||
    (e instanceof DOMException && e.name === 'AbortError')
  ) {
    return "Can't reach WineLM. Check your connection and try again.";
  }
  return 'Something went wrong. Please try again.';
}
