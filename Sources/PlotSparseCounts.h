#pragma once

#include <algorithm>

// One pointer per plot. An allocated row contains one presence bit per slot,
// followed by the nonzero signed shorts in slot order. The mask is split into
// 16-bit words so a slot index is never used as an unbounded shift count.
template<int Slots>
class PlotSparseCounts
{
	enum { Header = (Slots + 15) / 16 };
	short* m_row;

	PlotSparseCounts(const PlotSparseCounts&);
	PlotSparseCounts& operator=(const PlotSparseCounts&);

	static unsigned bit(int index) { return 1U << (index % 16); }

	static int count(unsigned bits)
	{
		int n = 0;
		while (bits)
		{
			bits &= bits - 1;
			++n;
		}
		return n;
	}

	unsigned word(int index) const
	{
		return static_cast<unsigned short>(m_row[index]);
	}

	int offset(int index) const
	{
		int pos = Header + count(word(index / 16) & (bit(index) - 1));
		for (int i = 0; i < index / 16; ++i)
		{
			pos += count(word(i));
		}
		return pos;
	}

public:
	PlotSparseCounts() : m_row(NULL) {}
	~PlotSparseCounts() { delete[] m_row; }

	bool empty() const { return m_row == NULL; }

	void clear()
	{
		delete[] m_row;
		m_row = NULL;
	}

	short get(int index) const
	{
		return m_row && (word(index / 16) & bit(index)) ? m_row[offset(index)] : 0;
	}

	// Only insertion and removal change the allocation. Return whether the
	// stored value changed so danger cache notifications remain conditional.
	bool set(int index, short value)
	{
		const int group = index / 16;
		const unsigned flag = bit(index);
		if (!m_row)
		{
			if (!value) return false;
			m_row = new short[Header + 1]();
			m_row[group] = static_cast<short>(flag);
			m_row[Header] = value;
			return true;
		}

		const bool present = (word(group) & flag) != 0;
		if (!present && !value) return false;
		const int pos = offset(index);
		if (present && value)
		{
			if (m_row[pos] == value) return false;
			m_row[pos] = value;
			return true;
		}

		int end = Header;
		for (int i = 0; i < Header; ++i)
		{
			end += count(word(i));
		}
		if (present && end == Header + 1)
		{
			clear();
			return true;
		}

		short* next = new short[end + (present ? -1 : 1)];
		std::copy(m_row, m_row + pos, next);
		next[group] = static_cast<short>(word(group) ^ flag);
		if (present)
		{
			std::copy(m_row + pos + 1, m_row + end, next + pos);
		}
		else
		{
			next[pos] = value;
			std::copy(m_row + pos, m_row + end, next + pos + 1);
		}
		delete[] m_row;
		m_row = next;
		return true;
	}

	// Convert once at the save boundary instead of resizing for every slot.
	void assign(const short* values)
	{
		short packed[Header + Slots] = {};
		int end = Header;
		for (int i = 0; i < Slots; ++i)
		{
			if (values[i])
			{
				packed[i / 16] = static_cast<short>(packed[i / 16] | bit(i));
				packed[end++] = values[i];
			}
		}
		short* next = NULL;
		if (end != Header)
		{
			next = new short[end];
			std::copy(packed, packed + end, next);
		}
		delete[] m_row;
		m_row = next;
	}

	void expand(short* values) const
	{
		int pos = Header;
		for (int i = 0; i < Slots; ++i)
		{
			values[i] = m_row && (word(i / 16) & bit(i)) ? m_row[pos++] : 0;
		}
	}
};
