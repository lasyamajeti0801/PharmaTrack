import { AlertCircle, CheckCircle2, KeyRound, Mail } from 'lucide-react';
import React, { useState } from 'react';
import { Link } from 'react-router-dom';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { ApiRequestError } from '@/lib/apiClient';
import { authService } from '@/services/authService';

export function PasswordResetPage() {
  const [email, setEmail] = useState('');
  const [uid, setUid] = useState('');
  const [token, setToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [mode, setMode] = useState<'request' | 'confirm'>('request');
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setStatusMessage(null);
    setSubmitting(true);
    try {
      const msg = await authService.requestPasswordReset(email.trim());
      setStatusMessage(msg);
      setMode('confirm');
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : 'Unable to send reset request.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setStatusMessage(null);
    setSubmitting(true);
    try {
      const msg = await authService.confirmPasswordReset({
        uid: uid.trim(),
        token: token.trim(),
        new_password: newPassword,
        new_password_confirm: confirmPassword,
      });
      setStatusMessage(msg);
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : 'Failed to reset password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-[70vh] items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-navy text-white">
            <KeyRound className="h-5 w-5 text-teal-light" />
          </div>
          <CardTitle className="mt-2">Password Recovery</CardTitle>
          <CardDescription>
            {mode === 'request'
              ? 'Request a cryptographic password reset token.'
              : 'Enter the reset UID, token, and your new password.'}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {error && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive"
            >
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}
          {statusMessage && (
            <div className="flex items-center gap-2 rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200">
              <CheckCircle2 className="h-4 w-4 shrink-0" />
              <span>{statusMessage}</span>
            </div>
          )}

          {mode === 'request' ? (
            <form onSubmit={handleRequest} className="space-y-4">
              <div className="space-y-1.5">
                <label htmlFor="reset-email" className="text-sm font-medium">
                  Account Email
                </label>
                <div className="relative">
                  <Mail className="absolute left-3 top-3 h-4 w-4 text-muted-foreground" />
                  <input
                    id="reset-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@pharmatrack.io"
                    className="h-10 w-full rounded-md border bg-background pl-9 pr-3 text-sm"
                  />
                </div>
              </div>
              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? 'Sending...' : 'Send Reset Instructions'}
              </Button>
            </form>
          ) : (
            <form onSubmit={handleConfirm} className="space-y-3">
              <input
                type="text"
                required
                value={uid}
                onChange={(e) => setUid(e.target.value)}
                placeholder="Reset UID"
                aria-label="Reset UID"
                className="h-10 w-full rounded-md border bg-background px-3 text-sm"
              />
              <input
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Reset Token"
                aria-label="Reset Token"
                className="h-10 w-full rounded-md border bg-background px-3 text-sm"
              />
              <input
                type="password"
                required
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="New Password"
                aria-label="New Password"
                className="h-10 w-full rounded-md border bg-background px-3 text-sm"
              />
              <input
                type="password"
                required
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                placeholder="Confirm New Password"
                aria-label="Confirm New Password"
                className="h-10 w-full rounded-md border bg-background px-3 text-sm"
              />
              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? 'Updating...' : 'Reset Password'}
              </Button>
            </form>
          )}

          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <button
              type="button"
              onClick={() => setMode((m) => (m === 'request' ? 'confirm' : 'request'))}
              className="text-teal hover:underline"
            >
              {mode === 'request' ? 'Already have a token?' : 'Request a new token'}
            </button>
            <Link to="/login" className="hover:underline">
              Back to Sign In
            </Link>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
