import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { App } from './App';

describe('App foundation', () => {
  it('renders PharmaTrack header and control center card', () => {
    render(<App />);
    expect(screen.getByText('PharmaTrack')).toBeInTheDocument();
    expect(screen.getByText('Supply Chain Control Center')).toBeInTheDocument();
  });
});
