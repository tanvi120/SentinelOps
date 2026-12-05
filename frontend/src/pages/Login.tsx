import { useState, type FormEvent } from "react";
import { Activity, KeyRound } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { errorMessage } from "../api/client";
import { Button, ErrorState, Field, Notice, inputCls } from "../components/ui";

export default function Login() {
  const { login, notice } = useAuth();
  const [key, setKey] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (pending || !key.trim()) return;
    setPending(true);
    setError(null);
    try {
      await login(key);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="flex min-h-full items-center justify-center p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-lg bg-brand-600/20 text-brand-400">
            <Activity className="h-7 w-7" />
          </div>
          <h1 className="text-2xl font-semibold text-white">SentinelOps</h1>
          <p className="mt-1 text-sm text-slate-400">Detect. Diagnose. Repair. Verify.</p>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded-lg border border-ink-600/70 bg-ink-800 p-6">
          {notice && <Notice tone="amber">{notice}</Notice>}
          <Field label="API key" hint="Admin, operator or viewer key configured on the backend. Kept for this browser tab only.">
            <div className="relative">
              <KeyRound className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
              <input
                type="password"
                autoComplete="off"
                spellCheck={false}
                className={inputCls + " pl-9"}
                value={key}
                onChange={(e) => setKey(e.target.value)}
                placeholder="Enter your X-API-Key"
                autoFocus
              />
            </div>
          </Field>
          {error && <ErrorState message={error} />}
          <Button type="submit" variant="primary" className="w-full" loading={pending} disabled={!key.trim()}>
            Sign in
          </Button>
        </form>
      </div>
    </div>
  );
}
