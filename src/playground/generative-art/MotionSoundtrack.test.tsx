import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import { QualityBadge } from './MotionSoundtrack';
import type { MotionQuality } from './motionApi';

afterEach(cleanup);

const delivered: MotionQuality = {
  passed: true,
  sections: [
    {
      name: 'voice',
      passed: true,
      skipped: false,
      gating: true,
      attempts: 1,
      note: '',
      checks: [
        {
          name: 'transcript_cer',
          passed: true,
          warning: false,
          value: '0.09',
          limit: '< 0.15',
          detail: '',
        },
        {
          name: 'speech_coverage',
          passed: false,
          warning: true,
          value: '0.573',
          limit: '>= 0.6',
          detail: '',
        },
      ],
    },
  ],
};

it('shows a warning with a neutral icon, never a failure cross', () => {
  render(<QualityBadge quality={delivered} language="en" />);
  expect(screen.getByText('Quality checks passed, with notes')).toBeInTheDocument();
  expect(screen.getByLabelText('warning')).toHaveTextContent('ⓘ');
  expect(screen.queryByLabelText('failed')).not.toBeInTheDocument();
  expect(screen.queryByText('✗')).not.toBeInTheDocument();
  expect(screen.getByText(/parts of the video are silent/)).toBeInTheDocument();
});

it('explains the warning in Persian', () => {
  render(<QualityBadge quality={delivered} language="fa" />);
  expect(screen.getByText('بررسی کیفیت تأیید شد، با توضیح')).toBeInTheDocument();
  expect(screen.getByLabelText('هشدار')).toHaveTextContent('ⓘ');
  expect(screen.getByText(/بخش‌هایی از ویدیو بی‌صداست/)).toBeInTheDocument();
});

it('still marks a hard failure with a cross', () => {
  const failed: MotionQuality = {
    passed: false,
    sections: [
      {
        ...delivered.sections[0]!,
        passed: false,
        checks: [
          {
            name: 'clipping_samples',
            passed: false,
            warning: false,
            value: '27',
            limit: '< 3',
            detail: '',
          },
        ],
      },
    ],
  };
  render(<QualityBadge quality={failed} language="en" />);
  expect(screen.getByText('Quality check failed')).toBeInTheDocument();
  expect(screen.getByLabelText('failed')).toHaveTextContent('✗');
});
