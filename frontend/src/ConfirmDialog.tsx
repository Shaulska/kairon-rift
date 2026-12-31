// SPDX-License-Identifier: AGPL-3.0-only
import { createContext, useCallback, useContext, useLayoutEffect, useRef, useState } from "react";
import { Button, useModalDialog } from "./WorkspaceUi";

type Confirm = (message: string, action: string) => Promise<boolean>;
type Prompt = { message: string; action: string; resolve: (answer: boolean) => void };

export const Confirmation = createContext<Confirm>(async () => false);
export const useConfirmation = () => useContext(Confirmation);

function ConfirmDialog({ prompt, answer }: { prompt: Prompt; answer: (accepted: boolean) => void }) {
  const dialog = useModalDialog(() => answer(false));
  return <dialog {...dialog} role="dialog" aria-modal="true" aria-labelledby="confirm-heading"
    aria-describedby="confirm-description" className="kr-z3-dialog kr-confirm">
    <h2 id="confirm-heading">{prompt.action}</h2>
    <p id="confirm-description">{prompt.message}</p>
    <div className="kr-actions">
      <Button variant="ghost" onClick={() => answer(false)}>Cancel</Button>
      <Button onClick={() => answer(true)}>{prompt.action}</Button>
    </div>
  </dialog>;
}

export function useConfirmationHost(scope: string) {
  const [prompt, setPrompt] = useState<Prompt | null>(null);
  const pending = useRef<Prompt | null>(null);
  const answer = useCallback((accepted: boolean) => {
    pending.current?.resolve(accepted);
    pending.current = null;
    setPrompt(null);
  }, []);
  // A selection never authorizes a different session, revision or destination.
  useLayoutEffect(() => () => answer(false), [scope, answer]);
  const confirm = useCallback<Confirm>((message, action) => new Promise(resolve => {
    if (pending.current) return resolve(false);
    pending.current = { message, action, resolve };
    setPrompt(pending.current);
  }), []);
  return { confirm, dialog: prompt && <ConfirmDialog prompt={prompt} answer={answer} /> };
}
