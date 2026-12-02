import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { ui } from "@shared/i18n";
import { css } from "@shared/ditto/runtime";
import "./pretest.css";

const BUTTON = "display: inline-flex; align-items: center; justify-content: center; min-height: 52px; box-sizing: border-box; padding: 6px 24px; border-radius: 26px; font-family: inherit; font-size: 22px; font-weight: 700; cursor: pointer; white-space: nowrap";

export default function ProposalRevision({ onReject }: { onReject: (note: string) => Promise<void> }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [note, setNote] = useState("");
  const rejection = useMutation({ mutationFn: onReject });
  const canSubmit = Boolean(note.trim()) && !rejection.isPending;

  return (
    <>
      <button type="button" className="cta" aria-haspopup="dialog" onClick={() => dialog.current?.showModal()} style={css(`${BUTTON}; min-height: 60px; border-radius: 30px; padding: 6px 30px; background: #FFFFFF; border: 1.5px solid #14194D; color: #14194D; font-size: 24px`)}>
        다른 변경안 받기
      </button>
      <dialog ref={dialog} className="pt-revision-dialog" aria-labelledby="proposal-revision-title" style={css("box-sizing: border-box; width: 680px; max-width: calc(100% - 48px); padding: 32px 36px; border: 1.5px solid #E4E6F0; border-radius: 28px; background: #FFFFFF; color: #14194D; box-shadow: 0 24px 60px rgba(20,25,77,0.25)")}>
        <form onSubmit={event => {
          event.preventDefault();
          if (canSubmit) rejection.mutate(note.trim());
        }} style={css("display: flex; flex-direction: column; gap: 16px")}>
          <h2 id="proposal-revision-title" style={css("margin: 0; font-size: 30px")}>다른 변경안 받기</h2>
          <label htmlFor="reject-note" style={css("font-size: 22px; font-weight: 700")}>이 변경안이 마음에 들지 않으면 사유를 적고 다른 안을 받아요</label>
          <textarea id="reject-note" rows={2} maxLength={2000} value={note} disabled={rejection.isPending} onChange={event => setNote(event.target.value)} placeholder="예: 향료는 그대로 두고 싶어요" style={css("font-family: inherit; font-size: 22px; color: #14194D; background: #F6F7FB; border: 1.5px solid #E4E6F0; border-radius: 16px; padding: 12px 16px; resize: vertical")} />
          {rejection.isError && <p role="alert" style={css("margin: 0; font-size: 20px; color: #B3261E")}>다른 변경안을 받지 못했어요. 잠시 뒤에 다시 해 주세요.</p>}
          <div style={css("display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 12px")}>
            <button type="button" onClick={() => dialog.current?.close()} style={css(`${BUTTON}; background: #F6F7FB; border: none; color: #14194D`)}>닫기</button>
            <button type="submit" disabled={!canSubmit} style={css(`${BUTTON}; background: #14194D; border: none; color: #FFFFFF; opacity: ${canSubmit ? 1 : 0.4}`)}>
              {rejection.isPending ? ui("다른 변경안을 준비하는 중") : ui("반려하고 다른 변경안 받기")}
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
