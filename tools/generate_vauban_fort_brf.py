#!/usr/bin/env python3
"""
Procedural Vauban Star Fort BRF Builder for warband-mod-1815.

Generates Resource/vauban_star_fort_1815.brf containing:
  - vauban_star_fort_pentagon (.1, .2) + bo_vauban_star_fort_pentagon
  - vauban_star_fort_square   (.1, .2) + bo_vauban_star_fort_square

Materials bound to existing entries in Resource/props_legacy2.brf:
  - bricks2            (c_sumter_brick_brown + c_sumter_brick_brown_n)
  - new_cornerstones_a (new_cornerstones_a + new_cornerstones_a_bp)
  - tile_cobblestone   (tile_cobblestone + tile_cobblestone_n)
"""

import math
import os
import struct
from typing import Dict, List, Tuple

Vec2 = Tuple[float, float]
Vec3 = Tuple[float, float, float]


def normalize2(vx: float, vy: float) -> Vec2:
    length = math.hypot(vx, vy)
    if length < 1e-9:
        return (0.0, 0.0)
    return (vx / length, vy / length)


def normalize3(vx: float, vy: float, vz: float) -> Vec3:
    length = math.sqrt(vx * vx + vy * vy + vz * vz)
    if length < 1e-9:
        return (0.0, 0.0, 1.0)
    return (vx / length, vy / length, vz / length)


def dist2(a: Vec2, b: Vec2) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1])


def lerp2(a: Vec2, b: Vec2, t: float) -> Vec2:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def tri_normal(v0: Vec3, v1: Vec3, v2: Vec3) -> Vec3:
    ax, ay, az = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
    bx, by, bz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
    nx = ay * bz - az * by
    ny = az * bx - ax * bz
    nz = ax * by - ay * bx
    return normalize3(nx, ny, nz)


def offset_polyline(pts: List[Vec2], offset: float) -> List[Vec2]:
    n = len(pts)
    out: List[Vec2] = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p_curr = pts[i]
        p_next = pts[(i + 1) % n]

        e1x, e1y = normalize2(p_curr[0] - p_prev[0], p_curr[1] - p_prev[1])
        e2x, e2y = normalize2(p_next[0] - p_curr[0], p_next[1] - p_curr[1])

        n1x, n1y = -e1y, e1x
        n2x, n2y = -e2y, e2x

        mx, my = normalize2(n1x + n2x, n1y + n2y)
        denom = mx * n1x + my * n1y
        if abs(denom) < 0.25:
            denom = 0.25 if denom >= 0 else -0.25
        scale = min(abs(offset / denom), abs(offset) * 2.5) * (1.0 if offset >= 0 else -1.0)
        if denom < 0:
            scale = -scale
        out.append((p_curr[0] + mx * scale, p_curr[1] + my * scale))
    return out


def build_vauban_footprint(
    sides: int = 5,
    r_curtain: float = 52.0,
    bastion_reach: float = 22.0,
    flank_width: float = 8.5,
    gorge_half_angle_deg: float = 16.0,
) -> Tuple[List[Vec2], List[str]]:
    pts: List[Vec2] = []
    seg_types: List[str] = []

    for i in range(sides):
        theta_base = -math.pi / 2.0 - math.pi / sides + i * (2.0 * math.pi / sides)
        g_angle = math.radians(gorge_half_angle_deg)
        a_in = theta_base - g_angle
        a_tip = theta_base
        a_out = theta_base + g_angle

        c_in = (r_curtain * math.cos(a_in), r_curtain * math.sin(a_in))
        tip = ((r_curtain + bastion_reach) * math.cos(a_tip), (r_curtain + bastion_reach) * math.sin(a_tip))

        bis_x, bis_y = math.cos(a_tip), math.sin(a_tip)
        tan_x, tan_y = -bis_y, bis_x

        shoulder_in = (
            c_in[0] + bis_x * flank_width - tan_x * (flank_width * 0.28),
            c_in[1] + bis_y * flank_width - tan_y * (flank_width * 0.28),
        )
        c_out = (r_curtain * math.cos(a_out), r_curtain * math.sin(a_out))
        shoulder_out = (
            c_out[0] + bis_x * flank_width + tan_x * (flank_width * 0.28),
            c_out[1] + bis_y * flank_width + tan_y * (flank_width * 0.28),
        )

        pts.extend([c_in, shoulder_in, tip, shoulder_out, c_out])
        seg_types.extend(["flank_r", "face_r", "face_l", "flank_l", "curtain"])

    return pts, seg_types


class MeshCollector:
    def __init__(self, uv_scale: float = 4.0) -> None:
        self.uv_scale = uv_scale
        # mat_name -> list of (v0, v1, v2, v3, uv0, uv1, uv2, uv3) quads
        self.quads_by_mat: Dict[str, List[Tuple[Vec3, Vec3, Vec3, Vec3, Vec2, Vec2, Vec2, Vec2]]] = {}

    def add_quad(
        self,
        mat: str,
        v0: Vec3,
        v1: Vec3,
        v2: Vec3,
        v3: Vec3,
        uv0: Vec2,
        uv1: Vec2,
        uv2: Vec2,
        uv3: Vec2,
    ) -> None:
        self.quads_by_mat.setdefault(mat, []).append((v0, v1, v2, v3, uv0, uv1, uv2, uv3))

    def add_sloped_wall_quad(
        self,
        mat: str,
        b0: Vec2,
        b1: Vec2,
        t0: Vec2,
        t1: Vec2,
        z_bot: float,
        z_top: float,
    ) -> None:
        seg_len = dist2(b0, b1)
        if seg_len < 1e-5:
            return
        slope_h = math.hypot(z_top - z_bot, dist2(b0, t0))
        u0, u1 = 0.0, seg_len / self.uv_scale
        v0, v1 = 0.0, slope_h / self.uv_scale
        self.add_quad(
            mat,
            (b0[0], b0[1], z_bot),
            (b1[0], b1[1], z_bot),
            (t1[0], t1[1], z_top),
            (t0[0], t0[1], z_top),
            (u0, v0),
            (u1, v0),
            (u1, v1),
            (u0, v1),
        )

    def add_deck_quad(
        self,
        mat: str,
        p0: Vec2,
        p1: Vec2,
        p2: Vec2,
        p3: Vec2,
        z0: float,
        z1: float,
        z2: float,
        z3: float,
    ) -> None:
        s = self.uv_scale
        self.add_quad(
            mat,
            (p0[0], p0[1], z0),
            (p1[0], p1[1], z1),
            (p2[0], p2[1], z2),
            (p3[0], p3[1], z3),
            (p0[0] / s, p0[1] / s),
            (p1[0] / s, p1[1] / s),
            (p2[0] / s, p2[1] / s),
            (p3[0] / s, p3[1] / s),
        )


def build_star_fort(
    sides: int,
    r_curtain: float,
    bastion_reach: float,
    flank_width: float = 8.5,
    wall_height: float = 5.0,
    parapet_height: float = 1.35,
    scarp_batter: float = 1.15,
    parapet_thick: float = 1.6,
    rampart_width: float = 7.5,
    gate_width: float = 5.0,
) -> Tuple[MeshCollector, MeshCollector]:
    outer_base, seg_types = build_vauban_footprint(
        sides=sides,
        r_curtain=r_curtain,
        bastion_reach=bastion_reach,
        flank_width=flank_width,
    )

    outer_top = offset_polyline(outer_base, scarp_batter)
    parapet_inner = offset_polyline(outer_top, parapet_thick)
    rampart_inner = offset_polyline(outer_top, parapet_thick + rampart_width)
    courtyard_base = offset_polyline(rampart_inner, 0.7)

    z_ground = 0.0
    z_deck = wall_height
    z_parapet = wall_height + parapet_height
    z_sill = wall_height + 0.65

    MAT_BRICK = "vauban_brick_nobump"
    MAT_STONE = "vauban_stone_nobump"
    MAT_DECK = "vauban_cobble_nobump"

    vis = MeshCollector(uv_scale=4.0)
    col = MeshCollector(uv_scale=4.0)

    n = len(outer_base)
    gate_seg_idx = next(idx for idx, st in enumerate(seg_types) if st == "curtain")

    for i in range(n):
        j = (i + 1) % n
        st = seg_types[i]

        b0, b1 = outer_base[i], outer_base[j]
        t0, t1 = outer_top[i], outer_top[j]
        pi0, pi1 = parapet_inner[i], parapet_inner[j]
        ri0, ri1 = rampart_inner[i], rampart_inner[j]
        cb0, cb1 = courtyard_base[i], courtyard_base[j]

        if i == gate_seg_idx:
            seg_len = dist2(b0, b1)
            half_gate = gate_width / 2.0
            t_left = max(0.15, 0.5 - half_gate / seg_len)
            t_right = min(0.85, 0.5 + half_gate / seg_len)

            for ta, tb in [(0.0, t_left), (t_right, 1.0)]:
                wb0, wb1 = lerp2(b0, b1, ta), lerp2(b0, b1, tb)
                wt0, wt1 = lerp2(t0, t1, ta), lerp2(t0, t1, tb)
                wpi0, wpi1 = lerp2(pi0, pi1, ta), lerp2(pi0, pi1, tb)
                wri0, wri1 = lerp2(ri0, ri1, ta), lerp2(ri0, ri1, tb)
                wcb0, wcb1 = lerp2(cb0, cb1, ta), lerp2(cb0, cb1, tb)

                vis.add_sloped_wall_quad(MAT_BRICK, wb0, wb1, wt0, wt1, z_ground, z_deck)
                col.add_sloped_wall_quad("col", wb0, wb1, wt0, wt1, z_ground, z_deck)

                vis.add_sloped_wall_quad(MAT_BRICK, wt0, wt1, wt0, wt1, z_deck, z_parapet)
                vis.add_deck_quad(MAT_STONE, wt0, wt1, wpi1, wpi0, z_parapet, z_parapet, z_parapet, z_parapet)
                vis.add_sloped_wall_quad(MAT_BRICK, wpi1, wpi0, wpi1, wpi0, z_deck, z_parapet)
                col.add_sloped_wall_quad("col", wt0, wt1, wt0, wt1, z_deck, z_parapet)
                col.add_deck_quad("col", wt0, wt1, wpi1, wpi0, z_parapet, z_parapet, z_parapet, z_parapet)
                col.add_sloped_wall_quad("col", wpi1, wpi0, wpi1, wpi0, z_deck, z_parapet)

                vis.add_deck_quad(MAT_DECK, wpi0, wpi1, wri1, wri0, z_deck, z_deck, z_deck, z_deck)
                col.add_deck_quad("col", wpi0, wpi1, wri1, wri0, z_deck, z_deck, z_deck, z_deck)

                vis.add_sloped_wall_quad(MAT_BRICK, wcb1, wcb0, wri1, wri0, z_ground, z_deck)
                col.add_sloped_wall_quad("col", wcb1, wcb0, wri1, wri0, z_ground, z_deck)

            gl_b, gl_t, gl_pi, gl_ri, gl_cb = (
                lerp2(b0, b1, t_left),
                lerp2(t0, t1, t_left),
                lerp2(pi0, pi1, t_left),
                lerp2(ri0, ri1, t_left),
                lerp2(cb0, cb1, t_left),
            )
            gr_b, gr_t, gr_pi, gr_ri, gr_cb = (
                lerp2(b0, b1, t_right),
                lerp2(t0, t1, t_right),
                lerp2(pi0, pi1, t_right),
                lerp2(ri0, ri1, t_right),
                lerp2(cb0, cb1, t_right),
            )

            vis.add_sloped_wall_quad(MAT_STONE, gl_b, gl_cb, gl_t, gl_ri, z_ground, z_deck)
            col.add_sloped_wall_quad("col", gl_b, gl_cb, gl_t, gl_ri, z_ground, z_deck)
            vis.add_sloped_wall_quad(MAT_STONE, gr_cb, gr_b, gr_ri, gr_t, z_ground, z_deck)
            col.add_sloped_wall_quad("col", gr_cb, gr_b, gr_ri, gr_t, z_ground, z_deck)

            vis.add_sloped_wall_quad(MAT_STONE, gl_t, gl_pi, gl_t, gl_pi, z_deck, z_parapet)
            vis.add_sloped_wall_quad(MAT_STONE, gr_pi, gr_t, gr_pi, gr_t, z_deck, z_parapet)
            col.add_sloped_wall_quad("col", gl_t, gl_pi, gl_t, gl_pi, z_deck, z_parapet)
            col.add_sloped_wall_quad("col", gr_pi, gr_t, gr_pi, gr_t, z_deck, z_parapet)

            vis.add_deck_quad(MAT_DECK, gl_t, gr_t, gr_ri, gl_ri, z_deck, z_deck, z_deck, z_deck)
            col.add_deck_quad("col", gl_t, gr_t, gr_ri, gl_ri, z_deck, z_deck, z_deck, z_deck)
            z_ceil = z_deck - 0.8
            vis.add_deck_quad(MAT_STONE, gl_ri, gr_ri, gr_t, gl_t, z_ceil, z_ceil, z_ceil, z_ceil)
            col.add_deck_quad("col", gl_ri, gr_ri, gr_t, gl_t, z_ceil, z_ceil, z_ceil, z_ceil)
            vis.add_sloped_wall_quad(MAT_STONE, gl_t, gr_t, gl_t, gr_t, z_ceil, z_deck)
            vis.add_sloped_wall_quad(MAT_STONE, gr_ri, gl_ri, gr_ri, gl_ri, z_ceil, z_deck)
            continue

        # Exterior scarp
        vis.add_sloped_wall_quad(MAT_BRICK, b0, b1, t0, t1, z_ground, z_deck)
        col.add_sloped_wall_quad("col", b0, b1, t0, t1, z_ground, z_deck)

        # Stone cordon ledge
        c0, c1 = lerp2(b0, t0, 0.93), lerp2(b1, t1, 0.93)
        ex, ey = normalize2(t1[0] - t0[0], t1[1] - t0[1])
        out_nx, out_ny = ey, -ex
        c0_out = (c0[0] + out_nx * 0.18, c0[1] + out_ny * 0.18)
        c1_out = (c1[0] + out_nx * 0.18, c1[1] + out_ny * 0.18)
        t0_out = (t0[0] + out_nx * 0.18, t0[1] + out_ny * 0.18)
        t1_out = (t1[0] + out_nx * 0.18, t1[1] + out_ny * 0.18)
        vis.add_sloped_wall_quad(MAT_STONE, c0_out, c1_out, t0_out, t1_out, z_deck - 0.32, z_deck)
        vis.add_deck_quad(MAT_STONE, t0_out, t1_out, t1, t0, z_deck, z_deck, z_deck, z_deck)

        # Terreplein deck
        vis.add_deck_quad(MAT_DECK, pi0, pi1, ri1, ri0, z_deck, z_deck, z_deck, z_deck)
        col.add_deck_quad("col", pi0, pi1, ri1, ri0, z_deck, z_deck, z_deck, z_deck)

        # Interior retaining wall
        vis.add_sloped_wall_quad(MAT_BRICK, cb1, cb0, ri1, ri0, z_ground, z_deck)
        col.add_sloped_wall_quad("col", cb1, cb0, ri1, ri0, z_ground, z_deck)

        # Parapet + embrasures
        seg_len = dist2(t0, t1)
        if st in ("face_r", "face_l") and seg_len >= 12.0:
            num_embrasures, embrasure_w = 2, 1.6
        elif st in ("flank_r", "flank_l") and seg_len >= 6.0:
            num_embrasures, embrasure_w = 1, 1.4
        else:
            num_embrasures, embrasure_w = 0, 0.0

        if num_embrasures == 0:
            vis.add_sloped_wall_quad(MAT_BRICK, t0, t1, t0, t1, z_deck, z_parapet)
            vis.add_deck_quad(MAT_STONE, t0, t1, pi1, pi0, z_parapet, z_parapet, z_parapet, z_parapet)
            vis.add_sloped_wall_quad(MAT_BRICK, pi1, pi0, pi1, pi0, z_deck, z_parapet)
            col.add_sloped_wall_quad("col", t0, t1, t0, t1, z_deck, z_parapet)
            col.add_deck_quad("col", t0, t1, pi1, pi0, z_parapet, z_parapet, z_parapet, z_parapet)
            col.add_sloped_wall_quad("col", pi1, pi0, pi1, pi0, z_deck, z_parapet)
        else:
            intervals: List[Tuple[float, float, bool]] = []
            cursor = 0.0
            for k in range(num_embrasures):
                center_t = (k + 1) / (num_embrasures + 1)
                half_t = (embrasure_w * 0.5) / seg_len
                e_start = max(cursor + 0.08, center_t - half_t)
                e_end = min(0.92, center_t + half_t)
                if e_start > cursor:
                    intervals.append((cursor, e_start, False))
                intervals.append((e_start, e_end, True))
                cursor = e_end
            if cursor < 1.0:
                intervals.append((cursor, 1.0, False))

            for ta, tb, is_embrasure in intervals:
                mt0, mt1 = lerp2(t0, t1, ta), lerp2(t0, t1, tb)
                mpi0, mpi1 = lerp2(pi0, pi1, ta), lerp2(pi0, pi1, tb)
                top_z = z_sill if is_embrasure else z_parapet
                mat_top = MAT_DECK if is_embrasure else MAT_STONE

                vis.add_sloped_wall_quad(MAT_BRICK, mt0, mt1, mt0, mt1, z_deck, top_z)
                vis.add_deck_quad(mat_top, mt0, mt1, mpi1, mpi0, top_z, top_z, top_z, top_z)
                vis.add_sloped_wall_quad(MAT_BRICK, mpi1, mpi0, mpi1, mpi0, z_deck, top_z)
                col.add_sloped_wall_quad("col", mt0, mt1, mt0, mt1, z_deck, top_z)
                col.add_deck_quad("col", mt0, mt1, mpi1, mpi0, top_z, top_z, top_z, top_z)
                col.add_sloped_wall_quad("col", mpi1, mpi0, mpi1, mpi0, z_deck, top_z)

                if is_embrasure:
                    vis.add_sloped_wall_quad(MAT_STONE, mt0, mpi0, mt0, mpi0, z_sill, z_parapet)
                    vis.add_sloped_wall_quad(MAT_STONE, mpi1, mt1, mpi1, mt1, z_sill, z_parapet)
                    col.add_sloped_wall_quad("col", mt0, mpi0, mt0, mpi0, z_sill, z_parapet)
                    col.add_sloped_wall_quad("col", mpi1, mt1, mpi1, mt1, z_sill, z_parapet)

        # Interior Ramps along non-gate curtains
        if st == "curtain" and i != gate_seg_idx:
            seg_len = dist2(cb0, cb1)
            if seg_len >= 18.0:
                ramp_w = 4.5
                ta, tb = 0.18, 0.82
                r_start = lerp2(cb0, cb1, ta)
                r_end = lerp2(cb0, cb1, tb)
                ex, ey = normalize2(cb1[0] - cb0[0], cb1[1] - cb0[1])
                in_nx, in_ny = -ey, ex
                r_start_in = (r_start[0] + in_nx * ramp_w, r_start[1] + in_ny * ramp_w)
                r_end_in = (r_end[0] + in_nx * ramp_w, r_end[1] + in_ny * ramp_w)

                vis.add_deck_quad(MAT_DECK, r_start, r_end, r_end_in, r_start_in, z_ground, z_deck, z_deck, z_ground)
                col.add_deck_quad("col", r_start, r_end, r_end_in, r_start_in, z_ground, z_deck, z_deck, z_ground)

                vis.add_quad(
                    MAT_BRICK,
                    (r_start_in[0], r_start_in[1], z_ground),
                    (r_end_in[0], r_end_in[1], z_ground),
                    (r_end_in[0], r_end_in[1], z_deck),
                    (r_start_in[0], r_start_in[1], z_ground),
                    (0.0, 0.0),
                    (dist2(r_start_in, r_end_in) / 4.0, 0.0),
                    (dist2(r_start_in, r_end_in) / 4.0, z_deck / 4.0),
                    (0.0, 0.0),
                )
                col.add_quad(
                    "col",
                    (r_start_in[0], r_start_in[1], z_ground),
                    (r_end_in[0], r_end_in[1], z_ground),
                    (r_end_in[0], r_end_in[1], z_deck),
                    (r_start_in[0], r_start_in[1], z_ground),
                    (0.0, 0.0),
                    (1.0, 0.0),
                    (1.0, 1.0),
                    (0.0, 0.0),
                )
                vis.add_sloped_wall_quad(MAT_BRICK, r_end_in, r_end, r_end_in, r_end, z_ground, z_deck)
                col.add_sloped_wall_quad("col", r_end_in, r_end, r_end_in, r_end, z_ground, z_deck)

    return vis, col


def pstr(s: str) -> bytes:
    b = s.encode("latin1")
    return struct.pack("<I", len(b)) + b


def pack_brf_mesh(mesh_name: str, mat_name: str, quads: List[Tuple[Vec3, Vec3, Vec3, Vec3, Vec2, Vec2, Vec2, Vec2]]) -> bytes:
    """Packs a single Warband BRF mesh entry."""
    positions: List[Vec3] = []
    pos_map: Dict[Tuple[int, int, int], int] = {}

    def get_pos_idx(p: Vec3) -> int:
        key = (round(p[0] * 10000), round(p[1] * 10000), round(p[2] * 10000))
        idx = pos_map.get(key)
        if idx is None:
            idx = len(positions)
            positions.append(p)
            pos_map[key] = idx
        return idx

    verts: List[Tuple[int, Vec3, Vec2]] = []
    faces: List[Tuple[int, int, int]] = []

    for v0, v1, v2, v3, uv0, uv1, uv2, uv3 in quads:
        # Split quad into 2 triangles (v0,v1,v2) and (v0,v2,v3), skipping degenerate tris
        tris = []
        if dist2((v0[0], v0[1]), (v1[0], v1[1])) + abs(v1[2] - v0[2]) > 1e-4 and \
           dist2((v1[0], v1[1]), (v2[0], v2[1])) + abs(v2[2] - v1[2]) > 1e-4 and \
           dist2((v2[0], v2[1]), (v0[0], v0[1])) + abs(v0[2] - v2[2]) > 1e-4:
            tris.append(((v0, uv0), (v1, uv1), (v2, uv2)))
        if dist2((v0[0], v0[1]), (v2[0], v2[1])) + abs(v2[2] - v0[2]) > 1e-4 and \
           dist2((v2[0], v2[1]), (v3[0], v3[1])) + abs(v3[2] - v2[2]) > 1e-4 and \
           dist2((v3[0], v3[1]), (v0[0], v0[1])) + abs(v0[2] - v3[2]) > 1e-4:
            tris.append(((v0, uv0), (v2, uv2), (v3, uv3)))

        for (pa, uva), (pb, uvb), (pc, uvc) in tris:
            n = tri_normal(pa, pb, pc)
            base_vi = len(verts)
            verts.append((get_pos_idx(pa), n, uva))
            verts.append((get_pos_idx(pb), n, uvb))
            verts.append((get_pos_idx(pc), n, uvc))
            faces.append((base_vi, base_vi + 1, base_vi + 2))

    buf = bytearray()
    buf += pstr(mesh_name)
    buf += struct.pack("<I", 0x00020000)  # Warband rfver=1 static mesh flags
    buf += pstr(mat_name)
    buf += struct.pack("<I", len(positions))
    for px, py, pz in positions:
        buf += struct.pack("<3f", px, py, pz)
    buf += struct.pack("<I", 0)  # n_skin
    buf += struct.pack("<I", 0)  # n_frames
    buf += struct.pack("<I", len(verts))
    for pos_idx, (nx, ny, nz), (u, v) in verts:
        buf += struct.pack("<II3f2f", pos_idx, 0xFFFFFFFF, nx, ny, nz, u, v)
    buf += struct.pack("<I", len(faces))
    for i0, i1, i2 in faces:
        buf += struct.pack("<3I", i0, i1, i2)
    return bytes(buf)


def pack_brf_body(body_name: str, quads: List[Tuple[Vec3, Vec3, Vec3, Vec3, Vec2, Vec2, Vec2, Vec2]]) -> bytes:
    """Packs a Warband BRF 'body' entry with a single 'manifold' part."""
    positions: List[Vec3] = []
    pos_map: Dict[Tuple[int, int, int], int] = {}

    def get_pos_idx(p: Vec3) -> int:
        key = (round(p[0] * 10000), round(p[1] * 10000), round(p[2] * 10000))
        idx = pos_map.get(key)
        if idx is None:
            idx = len(positions)
            positions.append(p)
            pos_map[key] = idx
        return idx

    poly_faces: List[List[int]] = []
    for v0, v1, v2, v3, *_ in quads:
        idxs = [get_pos_idx(v0), get_pos_idx(v1), get_pos_idx(v2), get_pos_idx(v3)]
        # Deduplicate degenerate vertices (e.g. ramp side triangles)
        dedup: List[int] = []
        for idx in idxs:
            if not dedup or dedup[-1] != idx:
                dedup.append(idx)
        if len(dedup) > 1 and dedup[0] == dedup[-1]:
            dedup.pop()
        if len(dedup) >= 3:
            poly_faces.append(dedup)

    buf = bytearray()
    buf += pstr(body_name)
    buf += pstr("manifold")
    buf += struct.pack("<I", len(positions))
    for px, py, pz in positions:
        buf += struct.pack("<3f", px, py, pz)
    buf += struct.pack("<I", len(poly_faces))
    for f in poly_faces:
        buf += struct.pack("<III", 0xFFFFFFFF, 0, len(f))
        for vi in f:
            buf += struct.pack("<I", vi)
    return bytes(buf)


def main() -> None:
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_brf = os.path.join(repo_root, "Resource", "vauban_star_fort_1815.brf")
    os.makedirs(os.path.dirname(out_brf), exist_ok=True)

    specs = [
        ("vauban_star_fort_pentagon", 5, 52.0, 22.0, 8.5),
        ("vauban_star_fort_square", 4, 40.0, 17.0, 7.0),
    ]

    mesh_entries: List[bytes] = []
    body_entries: List[bytes] = []

    mat_defs = [
        ("vauban_brick_nobump", "c_sumter_brick_brown"),
        ("vauban_stone_nobump", "new_cornerstones_a"),
        ("vauban_cobble_nobump", "tile_cobblestone"),
    ]
    mat_order = [m[0] for m in mat_defs]

    for base_name, sides, radius, reach, flank_w in specs:
        vis, col = build_star_fort(sides=sides, r_curtain=radius, bastion_reach=reach, flank_width=flank_w)
        sub_idx = 0
        for mat in mat_order:
            quads = vis.quads_by_mat.get(mat, [])
            if not quads:
                continue
            sub_name = base_name if sub_idx == 0 else f"{base_name}.{sub_idx}"
            mesh_entries.append(pack_brf_mesh(sub_name, mat, quads))
            sub_idx += 1
        col_quads = col.quads_by_mat.get("col", [])
        body_entries.append(pack_brf_body(f"bo_{base_name}", col_quads))

    brf = bytearray()
    brf += pstr("rfver ")
    brf += struct.pack("<I", 1)
    brf += pstr("material")
    brf += struct.pack("<I", len(mat_defs))
    for mat_name, diff_tex in mat_defs:
        brf += pstr(mat_name)
        brf += struct.pack("<I", 0)  # flags
        brf += pstr("standart_shader_nobump_nospec")
        brf += pstr(diff_tex)
        brf += pstr("none")  # diffuseB
        brf += pstr("none")  # bump
        brf += pstr("none")  # env
        brf += pstr("none")  # spec
        brf += struct.pack("<4f", 1.0, 0.0, 0.0, 0.0)
    brf += pstr("mesh")
    brf += struct.pack("<I", len(mesh_entries))
    for m in mesh_entries:
        brf += m
    brf += pstr("body")
    brf += struct.pack("<I", len(body_entries))
    for b in body_entries:
        brf += b
    brf += pstr("end")

    with open(out_brf, "wb") as f:
        f.write(brf)

    print(f"Wrote {out_brf} ({len(brf)} bytes, {len(mesh_entries)} meshes, {len(body_entries)} collision bodies)")


if __name__ == "__main__":
    main()
