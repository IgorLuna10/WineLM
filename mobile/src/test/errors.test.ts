import { describe, it, expect } from 'vitest';
import { ApiError, friendlyError } from '../api/errors';

describe('friendlyError mapping', () => {
  it('maps HTTP 413 to photo too large message', () => {
    expect(friendlyError(new ApiError(413))).toBe(
      'That photo is too large. Try a closer, smaller shot.'
    );
  });

  it('maps HTTP 415 to unsupported image format message', () => {
    expect(friendlyError(new ApiError(415))).toBe(
      'That image format is not supported.'
    );
  });

  it('maps HTTP 429 to rate limit message', () => {
    expect(friendlyError(new ApiError(429))).toBe(
      "You're scanning too fast. Wait a minute and try again."
    );
  });

  it('maps HTTP 500 to server error message', () => {
    expect(friendlyError(new ApiError(500))).toBe(
      'Something went wrong on our side. Please try again.'
    );
  });

  it('maps TypeError / network failure to connection check message', () => {
    expect(friendlyError(new TypeError('Failed to fetch'))).toBe(
      "Can't reach WineLM. Check your connection and try again."
    );
  });

  it('maps DOMException AbortError to connection check message', () => {
    const abortErr = new DOMException('The user aborted a request.', 'AbortError');
    expect(friendlyError(abortErr)).toBe(
      "Can't reach WineLM. Check your connection and try again."
    );
  });

  it('maps unknown errors to generic fallback message', () => {
    expect(friendlyError(new Error('Unknown error'))).toBe(
      'Something went wrong. Please try again.'
    );
  });
});
