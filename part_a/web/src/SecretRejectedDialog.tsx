import { useEffect, useRef } from "react";

interface SecretRejectedDialogProps {
  // What the API said.
  message: string;
  onLogIn: () => void;
  onDismiss: () => void;
}

/** Tells the person that the API refused a secret, over whatever page they are on. */
export function SecretRejectedDialog({ message, onLogIn, onDismiss }: SecretRejectedDialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);

  // `showModal` keeps the focus inside, which the `open` attribute does not.
  useEffect(() => {
    if (!dialog.current?.open) {
      dialog.current?.showModal();
    }
  }, []);

  return (
    <dialog ref={dialog} onClose={onDismiss} aria-labelledby="rejected-title">
      <h2 id="rejected-title">The API refused your secret</h2>
      <p>{message}</p>
      <button type="button" className="primary" onClick={onLogIn}>
        Log in
      </button>
    </dialog>
  );
}
