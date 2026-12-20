import {render, screen} from '@testing-library/react';
import {expect, it} from 'vitest';
import {PassageText} from './PassageText';

const grid = (cell: string) => 'Effects — <table><tbody><tr><th colspan="2">Roll &amp; result</th></tr><tr>'+cell+'</tr></tbody></table>';

it('keeps the heading, text and spans in a keyboard-scrollable source', () => {
  const {container} = render(<PassageText text={grid('<td rowspan="2">7</td><td>&lt;slow&gt;</td>')} />);
  expect(container).toHaveTextContent('Effects —');
  expect(screen.getByRole('region')).toHaveAttribute('tabindex','0');
  expect(screen.getByRole('columnheader',{name:'Roll & result'})).toHaveAttribute('colspan','2');
  expect(screen.getByText('7')).toHaveAttribute('rowspan','2');
  expect(screen.getByText('<slow>')).toBeVisible();
});

it.each(['ordinary text',grid('<td onclick="x">A</td>'),grid('<td><img src="x"/></td>'),
  grid('<td>unfinished'),grid('<td colspan="9999">x</td>'),grid('lost<td>A</td>')])
('preserves unsupported content as literal text', text => {
  const {container} = render(<PassageText text={text} />);
  expect(container.textContent).toBe(text);
  expect(container.querySelector('*')).toBeNull();
});
