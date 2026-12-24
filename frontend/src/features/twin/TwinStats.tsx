import { QuantityValue } from '@/components/provenance/QuantityValue'

import type { Twin } from './schemas'

/**
 * The numbers behind the picture.
 *
 * This is also the canvas's table view. A WebGL surface is unreadable to a
 * screen reader and unreadable in print, and the accessibility pass for any
 * visualisation in this project asks for an equivalent that is neither — so
 * every figure the geometry embodies is listed here, each one labelled.
 *
 * The figures that matter most for honesty come first: how far the surface is
 * from the mask, how deep the invented third dimension is, and how much of the
 * mask was found but not drawn.
 *
 * "Share of frame" earns its place for a reason the viewport cannot fix. The
 * camera zooms to fill, so a lesion covering 0.6% of a scan and one covering
 * 26% are the same size on screen, and for a small one the frame outline falls
 * outside the view entirely. Without this figure the picture silently implies
 * every lesion is enormous.
 */

function Figure({
  label,
  children,
  hint,
}: {
  label: string
  children: React.ReactNode
  hint?: string
}) {
  return (
    <div className="flex flex-col gap-0.5">
      <span className="qdt-label text-[10px]">{label}</span>
      {children}
      {hint ? <span className="text-[10px] leading-snug text-ink-3">{hint}</span> : null}
    </div>
  )
}

export function TwinStats({ twin }: { twin: Twin }) {
  const { geometry, regions, frame } = twin

  return (
    <div className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
      {geometry ? (
        <>
          <Figure label="Surface error" hint="furthest this surface strays from the mask">
            <QuantityValue quantity={geometry.tolerance} digits={2} showInterval={false} />
          </Figure>

          <Figure label="Extruded depth" hint="invented; the scan measures nothing here">
            <QuantityValue quantity={geometry.thickness} digits={0} showInterval={false} />
          </Figure>

          <Figure label="Triangles">
            <QuantityValue quantity={geometry.triangles} digits={0} showInterval={false} />
          </Figure>
        </>
      ) : null}

      <Figure
        label="Share of frame"
        hint="the camera zooms to fill, so size on screen is not scale"
      >
        <QuantityValue quantity={regions.frameCoverage} digits={4} showInterval={false} />
      </Figure>

      <Figure label="Regions found">
        <QuantityValue quantity={regions.found} digits={0} showInterval={false} />
      </Figure>

      <Figure
        label="Not drawn"
        hint={
          (regions.dropped.value ?? 0) > 0
            ? 'below the size floor; counted, not hidden'
            : 'every region found was drawn'
        }
      >
        <QuantityValue quantity={regions.droppedArea} digits={0} showInterval={false} />
      </Figure>

      {/*
        Shown for every scan, zero included: a lesion with no enclosed
        background should say so rather than be silent, since that is the
        reassuring case and silence reads the same as unmeasured. ADR-0058
        explains why the surface fills these and why rendering them is not
        worth building for an effect this small.
      */}
      <Figure
        label="Holes filled"
        hint={
          (regions.holesFound.value ?? 0) > 0
            ? 'enclosed background drawn as solid; see the note below'
            : 'no enclosed background, so the solid surface is faithful here'
        }
      >
        <QuantityValue quantity={regions.holesFound} digits={0} showInterval={false} />
      </Figure>

      <Figure label="Frame" hint="the scan this came from">
        <span className="qdt-num text-sm text-ink-1">
          {frame.width.value ?? '—'} × {frame.height.value ?? '—'} px
        </span>
      </Figure>

      {geometry ? (
        <>
          <Figure label="Build time">
            <QuantityValue quantity={geometry.buildMs} digits={0} showInterval={false} />
          </Figure>

          <Figure
            label="Budget passes"
            hint={
              (geometry.budgetAttempts.value ?? 1) > 1
                ? 'the surface was coarsened to fit'
                : 'fitted at full detail'
            }
          >
            <QuantityValue quantity={geometry.budgetAttempts} digits={0} showInterval={false} />
          </Figure>
        </>
      ) : null}
    </div>
  )
}
