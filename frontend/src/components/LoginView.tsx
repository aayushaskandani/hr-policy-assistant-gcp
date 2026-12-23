import { ShieldCheck } from 'lucide-react'

interface LoginViewProps {
  oauthConfigured: boolean
}

export function LoginView({ oauthConfigured }: LoginViewProps) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-950 p-4">
      <div className="w-full max-w-md rounded-2xl border border-white/10 bg-white p-8 shadow-2xl">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-md">
            <ShieldCheck className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-slate-900">HR Policy Assistant</h1>
          <p className="mt-1.5 text-sm text-slate-500">
            Sign in with your corporate Google account to access grounded, source-cited HR policy
            guidance.
          </p>
        </div>

        {oauthConfigured ? (
          <a
            href="/api/auth/login"
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500"
          >
            Continue with Google Workspace
          </a>
        ) : (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800">
            Google OAuth is not configured yet. Set <code>GOOGLE_OAUTH_CLIENT_ID</code> and{' '}
            <code>GOOGLE_OAUTH_CLIENT_SECRET</code> (or enable <code>AUTH_DEV_BYPASS=true</code>{' '}
            for local development).
          </div>
        )}
      </div>
    </div>
  )
}
