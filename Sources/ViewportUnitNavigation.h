#pragma once

namespace ViewportUnitNavigation
{
// Render-frame gate for explicit unit selection, independent of game turns.
class Gate
{
	bool m_pending;
	unsigned int m_started, m_observed;
	int m_settled;
public:
	Gate() : m_pending(false), m_started(0), m_observed(0), m_settled(0) {}
	void clear() { m_pending = false; m_settled = 0; }
	void begin(unsigned int frame)
	{
		m_pending = true;
		m_started = m_observed = frame;
		m_settled = 0;
	}
	bool pending() const { return m_pending; }
	bool renderedSinceStart(unsigned int frame) const { return frame - m_started >= 2; }
	void observe(unsigned int frame, bool sceneReady, bool cameraMoving)
	{
		if (!m_pending || frame == m_observed) return;
		m_observed = frame;
		if (!renderedSinceStart(frame) || !sceneReady || cameraMoving) m_settled = 0;
		else if (++m_settled >= 2) clear();
	}
};
}
