import { Haptics, ImpactStyle, NotificationType } from '@capacitor/haptics';

/** Safe Capacitor Haptics wrappers (§8.2: light on tab taps, medium on primary CTA, success on result/purchase, warning on block). */
export async function hapticTap(): Promise<void> {
  try {
    await Haptics.impact({ style: ImpactStyle.Light });
  } catch {
    // Web / simulator no-op
  }
}

export async function hapticPrimary(): Promise<void> {
  try {
    await Haptics.impact({ style: ImpactStyle.Medium });
  } catch {
    // Web / simulator no-op
  }
}

export async function hapticSuccess(): Promise<void> {
  try {
    await Haptics.notification({ type: NotificationType.Success });
  } catch {
    // Web / simulator no-op
  }
}

export async function hapticWarning(): Promise<void> {
  try {
    await Haptics.notification({ type: NotificationType.Warning });
  } catch {
    // Web / simulator no-op
  }
}
