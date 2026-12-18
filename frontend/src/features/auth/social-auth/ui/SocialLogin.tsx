// features/auth/social-auth/ui/SocialLogin.tsx
// The shell: divider + provider buttons + error surface. Knows NOTHING about
// how any provider works — only that each handle can launch(). The config
// array below is the frontend's registry book: one entry per provider.
import { FcGoogle } from "react-icons/fc";
import { FaFacebookF } from "react-icons/fa";
import type { IconType } from "react-icons";
import { Toast } from "@shared/ui";
import { useSocialAuth } from "../model/useSocialAuth";
import type { SocialProviderHandle } from "../model/useSocialAuth";
import { SocialProvider } from "@shared/api/social-providers";
import { useGoogleAuth } from "../model/providers/useGoogleAuth";
import { useFacebookAuth } from "../model/providers/useFacebookAuth";

interface ProviderButtonConfig {
  id: SocialProvider;
  label: string;
  Icon: IconType;
  handle: SocialProviderHandle;
  iconClass?: string;
}

export default function SocialLogin({ rememberMe }: { rememberMe: boolean }) {
  const { handleSocialAuth, isPending, formError, reset } = useSocialAuth();


  // The provider hooks only know (provider, token). Bind the login form's
  // remember-me flag here so it reaches the request.
  const onToken = (provider: SocialProvider, token: string) =>
    handleSocialAuth(provider, token, rememberMe);

  const google = useGoogleAuth({ onToken });
  const facebook = useFacebookAuth({ onToken });

  const providerButtons: ProviderButtonConfig[] = [
    { id: SocialProvider.GOOGLE, label: "Google", Icon: FcGoogle, handle: google },
    {
      id: SocialProvider.FACEBOOK,
      label: "Facebook",
      Icon: FaFacebookF,
      handle: facebook,
      iconClass: "text-blue-600",
    },
  ];

  return (
    <div className="mt-6">
      <div className="flex items-center gap-3 text-gray-400 text-sm">
        <span className="h-px bg-gray-200 flex-1" />
        OR CONTINUE WITH
        <span className="h-px bg-gray-200 flex-1" />
      </div>

      {formError && (
        <Toast type="error" onClose={reset}>
          {formError}
        </Toast>
      )}

      <div className="grid grid-cols-2 gap-3 mt-5">
        {providerButtons.map(({ id, label, Icon, handle, iconClass }) => (
          <button
            key={id}
            type="button"
            disabled={isPending}
            onClick={handle.launch}
            className="flex items-center justify-center gap-2 border rounded-lg py-3 font-semibold
                       hover:bg-gray-50 transition-colors disabled:opacity-60 disabled:cursor-not-allowed
                       text-gray-900 dark:text-white dark:hover:bg-gray-800"
          >
            <Icon size={20} className={iconClass} />
            {label}
          </button>
        ))}
      </div>

      {isPending && (
        <p className="text-center text-sm text-gray-500 mt-3">
          Authenticating...
        </p>
      )}
    </div>
  );
}
