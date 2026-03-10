class Piece:
    def __init__(self, source, start, length):
        self.source = source  # "original" or "add"
        self.start = start
        self.length = length

    def __repr__(self):
        return f"Piece({self.source}, {self.start}, {self.length})"


class PieceTable:
    def __init__(self, original_text=""):
        self.original = original_text
        self.add = ""
        self.pieces = []
        if len(original_text) > 0:
            self.pieces.append(Piece("original", 0, len(original_text)))
        self.length = len(original_text)

    def _get_piece_index(self, offset):
        """Finds the index of the piece containing the character at `offset`"""
        if offset < 0 or offset > self.length:
            raise IndexError("Offset out of bounds")
        
        if offset == self.length and self.length > 0:
            # If offset is right at the end, it technically falls after the last character.
            # Return the last piece.
            return len(self.pieces) - 1, self.pieces[-1].length

        current_offset = 0
        for i, piece in enumerate(self.pieces):
            if current_offset <= offset < current_offset + piece.length:
                return i, offset - current_offset
            current_offset += piece.length
        
        return len(self.pieces), 0

    def insert(self, text, index):
        if not text:
            return

        if index < 0 or index > self.length:
            raise IndexError("Offset out of bounds")

        add_start = len(self.add)
        self.add += text
        new_piece = Piece("add", add_start, len(text))

        if self.length == 0:
            self.pieces.append(new_piece)
        elif index == self.length:
            self.pieces.append(new_piece)
        elif index == 0:
            self.pieces.insert(0, new_piece)
        else:
            piece_idx, piece_offset = self._get_piece_index(index)
            target_piece = self.pieces[piece_idx]

            if piece_offset == 0:
                self.pieces.insert(piece_idx, new_piece)
            else:
                # Split the piece
                first_half = Piece(target_piece.source, target_piece.start, piece_offset)
                second_half = Piece(target_piece.source, target_piece.start + piece_offset, target_piece.length - piece_offset)
                
                self.pieces[piece_idx] = first_half
                self.pieces.insert(piece_idx + 1, new_piece)
                self.pieces.insert(piece_idx + 2, second_half)

        self.length += len(text)

    def delete(self, index, length):
        if length <= 0 or index < 0 or index + length > self.length:
            return

        start_piece_idx, start_offset = self._get_piece_index(index)
        end_piece_idx, end_offset = self._get_piece_index(index + length)

        if start_piece_idx == end_piece_idx:
            # Deletion is fully within a single piece
            target = self.pieces[start_piece_idx]
            first_half = Piece(target.source, target.start, start_offset)
            second_half = Piece(target.source, target.start + end_offset, target.length - end_offset)

            # Replace the target piece with the two halves (if they have length > 0)
            replacements = []
            if first_half.length > 0:
                replacements.append(first_half)
            if second_half.length > 0:
                replacements.append(second_half)
            
            self.pieces[start_piece_idx:start_piece_idx + 1] = replacements
        else:
            # Deletion spans across multiple pieces
            replacements = []
            start_target = self.pieces[start_piece_idx]
            if start_offset > 0:
                replacements.append(Piece(start_target.source, start_target.start, start_offset))
            
            # Note: For the end piece, if end_offset == 0, the entire end piece is preserved.
            # But wait, the character at index + length is the start of the end_piece_idx at end_offset.
            # So everything *before* end_offset in end_piece_idx is deleted.
            end_target = self.pieces[end_piece_idx] if end_piece_idx < len(self.pieces) else None
            
            end_replacements = []
            if end_target and end_offset < end_target.length:
                end_replacements.append(Piece(end_target.source, end_target.start + end_offset, end_target.length - end_offset))

            self.pieces[start_piece_idx:end_piece_idx + 1] = replacements + end_replacements

        self.length -= length

    def get_text(self):
        result = []
        for p in self.pieces:
            if p.source == "original":
                result.append(self.original[p.start:p.start + p.length])
            else:
                result.append(self.add[p.start:p.start + p.length])
        return "".join(result)
