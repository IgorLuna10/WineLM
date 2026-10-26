export class ApiError extends Error {
  status: number;

  constructor(status: number) {
    super(`API ${status}`);
    this.status = status;
  }
}

export function friendlyError(e: unknown): string {
  if (e instanceof ApiError) {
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
