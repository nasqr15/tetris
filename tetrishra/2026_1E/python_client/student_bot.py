from __future__ import annotations

from typing import Any

BOARD_WIDTH = 10
BOARD_HEIGHT = 20

PIECES = {
    "I": [[0, 0, 0, 0], [1, 1, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0]],
    "J": [[1, 0, 0], [1, 1, 1], [0, 0, 0]],
    "L": [[0, 0, 1], [1, 1, 1], [0, 0, 0]],
    "O": [[1, 1], [1, 1]],
    "S": [[0, 1, 1], [1, 1, 0], [0, 0, 0]],
    "T": [[0, 1, 0], [1, 1, 1], [0, 0, 0]],
    "Z": [[1, 1, 0], [0, 1, 1], [0, 0, 0]],
}

_plan: list[str] = []


def rotate_matrix(matrix):
    size = len(matrix)
    return [[matrix[size - 1 - y][x] for y in range(size)] for x in range(size)]


def rotations(matrix):
    result = []
    seen = set()
    current = matrix

    for _ in range(4):
        key = tuple(tuple(row) for row in current)
        if key not in seen:
            seen.add(key)
            result.append(current)
        current = rotate_matrix(current)

    return result


def occupied_bounds(matrix):
    xs = []

    for y in range(len(matrix)):
        for x in range(len(matrix[y])):
            if matrix[y][x]:
                xs.append(x)

    return min(xs), max(xs)


def clean_board(board):
    result = []

    for row in board:
        new_row = []
        for cell in row:
            if isinstance(cell, str) and cell.endswith("_active"):
                new_row.append(0)
            else:
                new_row.append(1 if cell else 0)
        result.append(new_row)

    return result


def collision(board, matrix, px, py):
    for y in range(len(matrix)):
        for x in range(len(matrix[y])):
            if not matrix[y][x]:
                continue

            bx = px + x
            by = py + y

            if bx < 0 or bx >= BOARD_WIDTH:
                return True
            if by >= BOARD_HEIGHT:
                return True
            if by >= 0 and board[by][bx]:
                return True

    return False


def drop_piece(board, matrix, x):
    y = -4

    while not collision(board, matrix, x, y + 1):
        y += 1

    new_board = [row[:] for row in board]

    for py in range(len(matrix)):
        for px in range(len(matrix[py])):
            if matrix[py][px]:
                by = y + py
                bx = x + px
                if by >= 0:
                    new_board[by][bx] = 1

    return new_board


def clear_lines(board):
    rows = []
    cleared = 0

    for row in board:
        if all(row):
            cleared += 1
        else:
            rows.append(row)

    while len(rows) < BOARD_HEIGHT:
        rows.insert(0, [0] * BOARD_WIDTH)

    return rows, cleared


def get_heights(board):
    hs = []

    for x in range(BOARD_WIDTH):
        h = 0
        for y in range(BOARD_HEIGHT):
            if board[y][x]:
                h = BOARD_HEIGHT - y
                break
        hs.append(h)

    return hs


def count_holes(board):
    holes = 0

    for x in range(BOARD_WIDTH):
        block_seen = False
        for y in range(BOARD_HEIGHT):
            if board[y][x]:
                block_seen = True
            elif block_seen:
                holes += 1

    return holes


def count_wells(heights):
    wells = 0

    for i in range(BOARD_WIDTH):
        left = heights[i - 1] if i > 0 else 99
        right = heights[i + 1] if i < BOARD_WIDTH - 1 else 99

        if heights[i] < left and heights[i] < right:
            wells += min(left, right) - heights[i]

    return wells


def evaluate(board, cleared):
    hs = get_heights(board)

    aggregate_height = sum(hs)
    max_height = max(hs)
    holes = count_holes(board)
    bumpiness = sum(abs(hs[i] - hs[i + 1]) for i in range(BOARD_WIDTH - 1))
    wells = count_wells(hs)

    used_columns = sum(1 for h in hs if h > 0)
    side_usage = hs[0] + hs[1] + hs[8] + hs[9]

    return (
        cleared * 3000
        - aggregate_height * 6
        - max_height * 45
        - holes * 220
        - bumpiness * 10
        - wells * 18
        + used_columns * 35
        + side_usage * 8
    )


def best_result_for_piece(board, matrix):
    best_score = -10**18
    best_board = None
    best_x = 0
    best_rot = 0

    all_rotations = rotations(matrix)

    for rot_index, mat in enumerate(all_rotations):
        min_x, max_x = occupied_bounds(mat)

        for x in range(-min_x, BOARD_WIDTH - max_x):
            if collision(board, mat, x, -4):
                continue

            simulated = drop_piece(board, mat, x)
            simulated, cleared = clear_lines(simulated)

            score = evaluate(simulated, cleared)

            if score > best_score:
                best_score = score
                best_board = simulated
                best_x = x
                best_rot = rot_index

    return best_score, best_board, best_x, best_rot


def build_plan(snapshot):
    board = clean_board(snapshot["board"])
    piece = snapshot["currentPiece"]

    current_x = piece["x"]
    current_matrix = piece["matrix"]
    next_type = snapshot.get("nextPieceType")

    best_score = -10**18
    best_x = current_x
    best_rot = 0

    all_rotations = rotations(current_matrix)

    for rot_index, mat in enumerate(all_rotations):
        min_x, max_x = occupied_bounds(mat)

        for x in range(-min_x, BOARD_WIDTH - max_x):
            if collision(board, mat, x, -4):
                continue

            simulated = drop_piece(board, mat, x)
            simulated, cleared = clear_lines(simulated)

            score = evaluate(simulated, cleared)

            if next_type in PIECES:
                next_score, _, _, _ = best_result_for_piece(simulated, PIECES[next_type])
                score += next_score * 0.55

            if score > best_score:
                best_score = score
                best_x = x
                best_rot = rot_index

    plan = []

    plan.extend(["rotate"] * best_rot)

    if best_x > current_x:
        plan.extend(["right"] * (best_x - current_x))
    elif best_x < current_x:
        plan.extend(["left"] * (current_x - best_x))

    plan.append("drop")
    return plan


def choose_command(snapshot: dict[str, Any]) -> str | None:
    global _plan

    if snapshot.get("gameOver"):
        return None

    if not _plan:
        _plan = build_plan(snapshot)

    if _plan:
        return _plan.pop(0)

    return "drop"