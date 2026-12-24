/**
 * Module 4 response shapes.
 *
 * Two of them, matching the two endpoints. The envelope is parsed strictly,
 * like every other feature. The vertex buffers are parsed strictly too, and
 * then checked for internal consistency — an index past the end of the position
 * array is not a type error, and WebGL does not raise on it. It draws nothing,
 * or draws a spike to the origin, and the console says only that an attribute
 * is out of range.
 */

import { z } from 'zod'

import { quantitySchema } from '@/types/quantity'

const frame = z
  .object({
    width: quantitySchema,
    height: quantitySchema,
    scale_px_per_unit: quantitySchema,
  })
  .transform((f) => ({
    width: f.width,
    height: f.height,
    scalePxPerUnit: f.scale_px_per_unit,
  }))

const geometry = z
  .object({
    triangles: quantitySchema,
    vertices: quantitySchema,
    tolerance: quantitySchema,
    thickness: quantitySchema,
    thickness_rule: z.string(),
    build_ms: quantitySchema,
    budget_attempts: quantitySchema,
  })
  .transform((g) => ({
    triangles: g.triangles,
    vertices: g.vertices,
    tolerance: g.tolerance,
    thickness: g.thickness,
    thicknessRule: g.thickness_rule,
    buildMs: g.build_ms,
    budgetAttempts: g.budget_attempts,
  }))

const regions = z
  .object({
    found: quantitySchema,
    rendered: quantitySchema,
    dropped: quantitySchema,
    rendered_area: quantitySchema,
    dropped_area: quantitySchema,
    frame_coverage: quantitySchema,
    min_region_px: quantitySchema,
    holes_found: quantitySchema,
    holes_area: quantitySchema,
    holes_note: z.string(),
  })
  .transform((r) => ({
    found: r.found,
    rendered: r.rendered,
    dropped: r.dropped,
    renderedArea: r.rendered_area,
    droppedArea: r.dropped_area,
    frameCoverage: r.frame_coverage,
    minRegionPx: r.min_region_px,
    holesFound: r.holes_found,
    holesArea: r.holes_area,
    holesNote: r.holes_note,
  }))

const curvature = z.object({
  mean: quantitySchema,
  reference: quantitySchema,
})

export const twinSchema = z
  .object({
    outcome: z.enum(['reconstructed', 'no_geometry']),
    frame,
    geometry: geometry.nullable(),
    regions,
    curvature: curvature.nullable(),
    mesh_url: z.string().nullish(),
    source_run_id: z.string(),
    stiffness: z.string(),
    note: z.string(),
  })
  .transform((t) => ({
    outcome: t.outcome,
    frame: t.frame,
    geometry: t.geometry,
    regions: t.regions,
    curvature: t.curvature,
    meshUrl: t.mesh_url ?? null,
    sourceRunId: t.source_run_id,
    stiffness: t.stiffness,
    note: t.note,
  }))

export type Twin = z.output<typeof twinSchema>

export const twinEnvelope = z.object({
  data: twinSchema,
  run: z.object({
    run_id: z.string(),
    git_sha: z.string(),
    seed: z.number(),
    model_version: z.string().nullish(),
    created_at: z.string(),
  }),
})

const meshRegion = z
  .object({
    area_px: z.number(),
    positions: z.array(z.number()),
    normals: z.array(z.number()),
    indices: z.array(z.number().int().nonnegative()),
    curvature: z.array(z.number()),
  })
  .superRefine((region, context) => {
    const vertices = region.positions.length / 3
    if (!Number.isInteger(vertices)) {
      context.addIssue({
        code: 'custom',
        message: `positions has ${region.positions.length} values, which is not a whole number of 3D points`,
      })
      return
    }
    if (region.normals.length !== region.positions.length) {
      context.addIssue({
        code: 'custom',
        message: 'every vertex needs exactly one normal',
      })
    }
    if (region.curvature.length !== vertices) {
      context.addIssue({
        code: 'custom',
        message: 'every vertex needs exactly one curvature value',
      })
    }
    if (region.indices.length % 3 !== 0) {
      context.addIssue({ code: 'custom', message: 'indices must come in threes' })
    }
    // The check this schema exists for.
    for (const index of region.indices) {
      if (index >= vertices) {
        context.addIssue({
          code: 'custom',
          message: `index ${index} refers to a vertex that is not there (${vertices} vertices)`,
        })
        return
      }
    }
  })
  .transform((region) => ({
    areaPx: region.area_px,
    positions: Float32Array.from(region.positions),
    normals: Float32Array.from(region.normals),
    indices: Uint32Array.from(region.indices),
    curvature: Float32Array.from(region.curvature),
  }))

export const meshSchema = z
  .object({
    scale_px_per_unit: z.number(),
    curvature_reference: z.number(),
    regions: z.array(meshRegion),
  })
  .transform((mesh) => ({
    scalePxPerUnit: mesh.scale_px_per_unit,
    curvatureReference: mesh.curvature_reference,
    regions: mesh.regions,
  }))

export type Mesh = z.output<typeof meshSchema>
export type MeshRegion = Mesh['regions'][number]
