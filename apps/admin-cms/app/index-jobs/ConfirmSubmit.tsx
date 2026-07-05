"use client";

import type { FormEvent, ReactNode } from "react";

type Props = {
  message: string;
  children: ReactNode;
};

export function ConfirmSubmit({ message, children }: Props) {
  function onSubmit(event: FormEvent<HTMLFormElement>) {
    if (!window.confirm(message)) {
      event.preventDefault();
    }
  }

  return <form onSubmit={onSubmit}>{children}</form>;
}
