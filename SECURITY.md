# Security policy

## Supported versions

| Version | Supported |
|---|---|
| Latest release | Yes |
| Older releases | No: update to the latest |

Supported systems: Ubuntu 24.04 and 26.04 (GNOME, amd64).

## Reporting a vulnerability

**Do not open a public issue.** Write to **info@dddigital.net** with subject "UbuSuite security", including: what you found, steps to reproduce, affected version and Ubuntu release, and the impact you see.

You can also use GitHub's "Report a vulnerability" (private advisory) on this repository if it is enabled.

We aim to reply within 7 days, and to tell you when a fix is released. Please give us reasonable time to fix before disclosing. This is a small independent project: there is no bounty.

## Scope

Of particular interest: the privileged helper (`helper/ubusuite-helper`, run via pkexec), the installer, the signed apt repository handling, and UbuRemote (remote control and terminal from the phone). Note that UbuRemote's terminal is full user access by design and is off until the user turns it on.
