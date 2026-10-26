import { useState } from 'react';
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';

export default function App() {
  const [src, setSrc] = useState<string>();
  return (
    <div className="p-6">
      <button
        className="rounded-xl bg-wine px-4 py-3 text-white"
        onClick={async () => {
          const p = await Camera.getPhoto({
            source: CameraSource.Prompt,
            resultType: CameraResultType.Uri,
            quality: 80,
          });
          setSrc(p.webPath);
        }}
      >
        Take photo
      </button>
      {src && (
        <img
          src={src}
          alt="Selected"
          className="mt-4 h-40 w-full rounded-xl object-cover"
        />
      )}
    </div>
  );
}
