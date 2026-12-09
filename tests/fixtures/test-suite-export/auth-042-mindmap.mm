<map version="freeplane 1.9.0">
<node TEXT="AUTH-042 - Password reset via email link">
<node TEXT="Strategy" POSITION="right">
<node TEXT="1- Cover the reset rules (token expiry, single use, rate limit) with API tests;"/>
<node TEXT="2- Cover the user-facing flow (request form, email link, new password form) with Playwright E2E tests;"/>
<node TEXT="3- Re-run the existing login and session E2E suites to catch regressions in authentication."/>
</node>
<node TEXT="Risks" POSITION="left">
<node TEXT="1- Reset tokens that do not expire or can be reused would allow account takeover;"/>
<node TEXT="2- Changing the password must invalidate existing sessions, which touches the shared session store."/>
</node>
<node TEXT="Test data" POSITION="right">
<node TEXT="1- One active user with a verified email, one locked user, one unverified user;"/>
<node TEXT="2- A reset token that is valid, one that is expired (older than 30 minutes) and one already used."/>
</node>
<node TEXT="Environments" POSITION="left">
<node TEXT="DEV"/>
<node TEXT="STAGING"/>
</node>
<node TEXT="Scenarios" POSITION="right">
<node TEXT="Happy path">
<node TEXT="Forgot password page">
<node TEXT="[E2E] Verify a registered user can request a reset link from the Forgot password page" COLOR="#2FA36B">
<node TEXT="Expected results:">
<node TEXT="1- Submitting a registered email shows 'Check your inbox for a reset link';"/>
<node TEXT="2- The submit button is disabled until a valid email format is typed."/>
</node>
</node>
</node>
<node TEXT="Reset password API">
<node TEXT="[API] Verify a valid token lets the user set a new password" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- POST /password-reset/confirm with a valid token and a compliant password returns 204;"/>
<node TEXT="2- The user can authenticate with the new password and not with the old one;"/>
<node TEXT="3- All existing sessions for the user are revoked."/>
</node>
</node>
<node TEXT="[API] Verify a token expires 30 minutes after it is issued" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- A token used at 29 minutes is accepted;"/>
<node TEXT="2- A token used at 31 minutes returns 410 with error code TOKEN_EXPIRED."/>
</node>
</node>
</node>
</node>
<node TEXT="Edge cases">
<node TEXT="[API] Verify the same response is returned for unregistered emails" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- Requesting a reset for an unknown email returns 202, exactly like a registered one;"/>
<node TEXT="2- No email is sent."/>
</node>
</node>
<node TEXT="[E2E-COSTLY] Verify nothing changes when the user closes the reset page without submitting" COLOR="#E5A94A">
<node TEXT="Expected results:">
<node TEXT="1- The old password still works."/>
</node>
</node>
<node TEXT="[MANUAL] Verify the reset email renders correctly in common email clients" COLOR="#111827">
<node TEXT="Expected results:">
<node TEXT="1- Logo, link button and expiry notice are visible in Gmail, Outlook and Apple Mail."/>
</node>
</node>
</node>
<node TEXT="Non-functional">
<node TEXT="[API] Verify reset requests are rate limited per email" COLOR="#3B82F6">
<node TEXT="Expected results:">
<node TEXT="1- The 6th request within 15 minutes for the same email returns 429."/>
</node>
</node>
</node>
</node>
<node TEXT="Open questions" POSITION="left">
<node TEXT="1- Should a locked account be able to reset its password, or must it be unlocked by support first?"/>
</node>
</node>
</map>
