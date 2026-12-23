import { Upload } from 'lucide-react'
import { useId, useRef, useState } from 'react'

/** Formats the API accepts. Mirrors `ACCEPTED` in `backend/app/uploads.py`. */
const ACCEPT = 'image/png,image/jpeg,image/bmp,image/tiff'

/**
 * Choosing a scan to analyse.
 *
 * A real `<input type="file">` does the work, visually hidden rather than
 * replaced: it brings keyboard access, the system file picker and form
 * semantics for free, and a div pretending to be a button brings none of them.
 * Drag-and-drop is layered on top for mouse users.
 *
 * Client-side validation is kept deliberately thin — the server decides, since
 * only the server can check what the bytes actually are. A file that passes
 * here can still be refused, and that refusal is shown rather than pre-empted.
 */
export function ScanPicker({
  onPick,
  pending,
}: {
  onPick: (file: File) => void
  pending: boolean
}) {
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const take = (files: FileList | null) => {
    const file = files?.[0]
    if (file) onPick(file)
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault()
        setDragging(false)
        take(event.dataTransfer.files)
      }}
      className={
        // A printed report is a record of a scan that was already analysed.
        // An upload dropzone on it invites an action the paper cannot take,
        // and costs a sixth of the first page.
        'qdt-no-print flex flex-col items-center gap-2 rounded-sm border border-dashed p-4 transition-colors ' +
        (dragging ? 'border-accent bg-surface-2' : 'border-hairline')
      }
    >
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept={ACCEPT}
        disabled={pending}
        onChange={(event) => {
          take(event.target.files)
          // Clearing lets the same file be chosen twice in a row, which
          // otherwise fires no change event and looks like a dead control.
          event.target.value = ''
        }}
        className="sr-only"
      />
      <label
        htmlFor={inputId}
        className={
          'inline-flex cursor-pointer items-center gap-2 rounded-sm bg-accent px-3 py-1.5 ' +
          'text-[12px] font-medium text-ink-inverse transition-opacity hover:opacity-90 ' +
          'focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent ' +
          (pending ? 'pointer-events-none opacity-60' : '')
        }
      >
        <Upload aria-hidden className="size-3.5" />
        {pending ? 'Analysing…' : 'Choose an ultrasound frame'}
      </label>
      <p className="m-0 text-center text-[11px] text-ink-3">
        PNG, JPEG, BMP or TIFF — or drop one here. Nothing is uploaded until you
        choose a file.
      </p>
    </div>
  )
}
