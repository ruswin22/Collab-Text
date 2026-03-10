import random
import bisect


class Identifier:
    def __init__(self, digit, site_id):
        self.digit = digit
        self.site_id = site_id

    def __lt__(self, other):
        if self.digit == other.digit:
            return self.site_id < other.site_id
        return self.digit < other.digit

    def __eq__(self, other):
        return self.digit == other.digit and self.site_id == other.site_id

    def __repr__(self):
        return f"({self.digit}, '{self.site_id}')"


class CharID:
    def __init__(self, positions):
        self.positions = positions

    def __lt__(self, other):
        for p1, p2 in zip(self.positions, other.positions):
            if p1 < p2: return True
            if p2 < p1: return False
        return len(self.positions) < len(other.positions)

    def __eq__(self, other):
        if len(self.positions) != len(other.positions):
            return False
        return all(p1 == p2 for p1, p2 in zip(self.positions, other.positions))

    def __repr__(self):
        return str(self.positions)


def generate_position_between(pos1, pos2, new_site, clock=0):
    id1 = pos1.positions if pos1 else []
    id2 = pos2.positions if pos2 else []
    new_id = []
    level = 0
    BASE = 32768  # Larger base = less chance of needing deep nesting

    while True:
        d1 = id1[level].digit if level < len(id1) else 0
        d2 = id2[level].digit if level < len(id2) else BASE
        s1 = id1[level].site_id if level < len(id1) else new_site
        # s2 = id2[level].site_id if level < len(id2) else new_site

        if d2 - d1 > 1:
            # There's a gap: pick a digit randomly in (d1, d2)
            new_digit = random.randint(d1 + 1, d2 - 1)
            new_id.append(Identifier(new_digit, new_site))
            return CharID(new_id)
        elif d2 - d1 == 1:
            # Adjacent digits: go deeper preserving d1
            new_id.append(Identifier(d1, s1))
            level += 1
        else:
            # d1 == d2: same digit, go deeper
            new_id.append(Identifier(d1, s1))
            level += 1


class CRDTDocument:
    """
    Each character is assigned a unique, globally sortable CharID (fractional index).
    char_ids and chars are kept strictly in sync.
    The PieceTable is rebuilt from the chars list on demand via get_text(),
    but for performance, we maintain a running string as well.
    """

    def __init__(self, site_id, initial_text=""):
        self.site_id = site_id
        self.clock = 0
        self.char_ids = []  # sorted list of CharID
        self.chars = []     # parallel list of characters, same order as char_ids

        if initial_text:
            prev = None
            for ch in initial_text:
                new_id = generate_position_between(prev, None, site_id, self.clock)
                self.clock += 1
                self.char_ids.append(new_id)
                self.chars.append(ch)
                prev = new_id

    def _find_sorted_index(self, char_id):
        return bisect.bisect_left(self.char_ids, char_id)

    def local_insert(self, text, visual_index):
        """
        Called when the local user inserts text at visual_index.
        visual_index is the character offset in the current document.
        Returns list of ops to broadcast.
        """
        ops = []
        for ch in text:
            # Clamp to valid range
            visual_index = max(0, min(visual_index, len(self.char_ids)))

            prev_id = self.char_ids[visual_index - 1] if visual_index > 0 else None
            next_id = self.char_ids[visual_index] if visual_index < len(self.char_ids) else None

            new_id = generate_position_between(prev_id, next_id, self.site_id, self.clock)
            self.clock += 1

            # Insert at visual_index (which is already the sorted position)
            self.char_ids.insert(visual_index, new_id)
            self.chars.insert(visual_index, ch)

            ops.append({
                'type': 'insert',
                'char': ch,
                'id': self.serialize_id(new_id)
            })
            visual_index += 1

        return ops

    def local_delete(self, visual_index, length):
        """
        Called when the local user deletes `length` characters starting at visual_index.
        Returns list of ops to broadcast.
        """
        ops = []
        for _ in range(length):
            visual_index = max(0, min(visual_index, len(self.char_ids) - 1))
            if not 0 <= visual_index < len(self.char_ids):
                break

            target_id = self.char_ids[visual_index]
            self.char_ids.pop(visual_index)
            self.chars.pop(visual_index)
            ops.append({
                'type': 'delete',
                'id': self.serialize_id(target_id)
            })

        return ops

    def remote_insert(self, char, serialized_id):
        """
        Received an insert op from a peer.
        Returns the visual index where the char was inserted (-1 if duplicate).
        """
        new_id = self.deserialize_id(serialized_id)
        index = self._find_sorted_index(new_id)

        # Idempotency: ignore duplicates
        if index < len(self.char_ids) and self.char_ids[index] == new_id:
            return -1

        self.char_ids.insert(index, new_id)
        self.chars.insert(index, char)
        return index

    def remote_delete(self, serialized_id):
        """
        Received a delete op from a peer.
        Returns the visual index where the char was removed (-1 if not found).
        """
        target_id = self.deserialize_id(serialized_id)
        index = self._find_sorted_index(target_id)

        if index < len(self.char_ids) and self.char_ids[index] == target_id:
            self.char_ids.pop(index)
            self.chars.pop(index)
            return index

        return -1

    def get_text(self):
        return "".join(self.chars)

    @staticmethod
    def serialize_id(char_id):
        return [{'digit': p.digit, 'site_id': p.site_id} for p in char_id.positions]

    @staticmethod
    def deserialize_id(data):
        return CharID([Identifier(d['digit'], d['site_id']) for d in data])
