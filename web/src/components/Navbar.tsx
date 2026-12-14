"use client";

import { useState } from "react";

const links = [
  { href: "#question", label: "Question" },
  { href: "#data", label: "Data" },
  { href: "#results", label: "Results" },
  { href: "#estimate", label: "Price a stone" },
  { href: "#ranges", label: "Ranges" },
  { href: "#limits", label: "Limits" },
];

export default function Navbar() {
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 border-b border-line bg-paper/92 backdrop-blur-md">
      <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-3">
        <a
          href="#top"
          className="font-serif text-lg font-semibold tracking-tight text-ink no-underline"
        >
          Diamond Price
        </a>

        <button
          className="md:hidden text-muted"
          onClick={() => setOpen(!open)}
          aria-label="Toggle navigation"
        >
          <svg
            width="24"
            height="24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          >
            {open ? (
              <path d="M6 6l12 12M6 18L18 6" />
            ) : (
              <path d="M4 7h16M4 12h16M4 17h16" />
            )}
          </svg>
        </button>

        <nav
          className={`${
            open ? "flex" : "hidden"
          } absolute left-0 right-0 top-full flex-col gap-1 border-b border-line bg-paper px-5 pb-4 md:static md:flex md:flex-row md:gap-5 md:border-0 md:bg-transparent md:p-0`}
        >
          {links.map((l) => (
            <a
              key={l.href}
              href={l.href}
              onClick={() => setOpen(false)}
              className="text-sm text-muted no-underline transition-colors hover:text-ink py-1.5 md:py-0"
            >
              {l.label}
            </a>
          ))}
        </nav>
      </div>
    </header>
  );
}
