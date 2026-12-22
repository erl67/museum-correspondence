from dataclasses import replace
from io import StringIO
from unittest.mock import patch

from correspondence.cli import parser, run
from correspondence.execution import InterruptedRequest, Quota, transcribe
from correspondence.images import fit_request, prepare_request
from correspondence.storage import read_json
from scripts.run_cmu_batch import BATCH, pending_items
from .helpers import Clock, FakeTransport, ServiceError, Workspace, document, response


class CmuQueueTests(Workspace):
    def test_catalogue_chronology_keeps_unfinished_records_across_collections(self):
        dates = ['1900 (year approximate)', '4 January 1898', '1 May 1894', '', 'May 1899', '3 May 1899']
        statuses = ['failed', 'complete', 'unprocessed', 'unprocessed', 'unprocessed', 'paused']
        items, records = [], []
        for index, (date, status) in enumerate(zip(dates, statuses), 1):
            item = dict(node=f'87{index:03}', catalogue_id=f'ltr_{index}', title='Fixture', pages=[1],
                        metadata={'Date': [date] if date else [], 'Genre': ['correspondence']})
            items.append(item)
            records.append(dict(letter_id=item['catalogue_id'], active=True, hints={'folder': BATCH}, execution=status))
        queue, counts = pending_items(items, records, awaiting_outcome={'ltr_3'})
        self.assertEqual([item['letter_id'] for item in queue], ['ltr_3', 'ltr_6', 'ltr_5', 'ltr_1', 'ltr_4'])
        self.assertEqual(queue[0]['status'], 'awaiting outcome')
        self.assertEqual(counts['complete'], 1)

    def test_corrected_cmu_date_drives_queue_order_without_editing_source(self):
        batch = 'Andrew Carnegie'
        item = dict(node='3NF8rrfVDh1lAS1eehlZ9XpZuGD', catalogue_id='ltr_corrected',
                    source_archive_id='PowerLibrary_3NF8rrfVDh1lAS1eehlZ9XpZuGD', title='Telegram',
                    pages=[1], metadata={'Date': ['14 April 1011']})
        earlier = dict(node='earlier', catalogue_id='ltr_earlier', title='Letter', pages=[1],
                       metadata={'Date': ['13 April 1911']})
        records = [dict(letter_id=row['catalogue_id'], active=True, hints={'folder': batch}, execution='unprocessed')
                   for row in (item, earlier)]

        queue, _ = pending_items([item, earlier], records, batch=batch)

        self.assertEqual([row['date'] for row in queue], ['13 April 1911', '14 April 1911'])
        self.assertEqual(item['metadata']['Date'], ['14 April 1011'])

    def test_cmu_queue_reuses_the_selected_reading_of_a_complete_duplicate(self):
        batch = 'Andrew Carnegie'
        items = [dict(node=node, catalogue_id=f'ltr_{node}', title='Fixture', pages=[1], metadata={})
                 for node in ('keep','copy','separate')]
        records = [dict(letter_id=item['catalogue_id'], active=True, hints={'folder':batch}, execution=status)
                   for item,status in zip(items, ('unprocessed','complete','unprocessed'), strict=True)]
        groups = {'keep': {'pages': {'keep':['aaa'],'copy':['bbb']}, 'reading': {'node':'copy'}}}
        queue, counts = pending_items(items, records, batch=batch, duplicates=groups)
        self.assertEqual([entry['node'] for entry in queue], ['separate'])
        self.assertEqual(dict(counts), {'complete':1,'unprocessed':1})

    def test_fitting_preserves_full_resolution_when_only_the_page_count_is_over_limit(self):
        self.setup_letter()
        config, request = fit_request(self.inventory, self.letter, replace(self.config, max_pages=1))
        self.assertEqual(config.max_edge, 0)
        self.assertEqual(config.max_pages, len(self.letter['image_ids']))
        self.assertEqual(config.quota_file, self.config.quota_file)
        self.assertEqual(request['image_data'], self.request['image_data'])

    def run_queue(self, order, answers, config, guides=None):
        fake = FakeTransport(answers)
        clock = Clock()
        quota = Quota(config, clock.time, clock.sleep)
        argv = ['--store', str(self.store.root), 'transcribe', '--output', str(self.root / 'exports')]
        for letter in order:
            argv.extend(('--pending-letter', letter['letter_id']))
        args = parser().parse_args(argv)
        with patch('correspondence.cli.load_config', return_value=config), \
                patch('correspondence.cli.Gemini', return_value=fake), \
                patch('correspondence.cli.api_key', return_value='synthetic-unused-key'), \
                patch('correspondence.cli.transcribe', side_effect=lambda *a, **kw: transcribe(
                    *a, **kw, quota=quota, sleep=clock.sleep)), \
                patch('correspondence.cli.time.sleep', side_effect=clock.sleep), \
                patch('sys.stdout', new_callable=StringIO) as output:
            self.assertEqual(run(args, reading_guides=guides, defer_unavailable=True), 1)
        return fake, output.getvalue(), clock

    def test_ordered_resume_skips_completed_and_continues_after_an_isolated_503(self):
        self.setup_letter(names=('A-B-1899-05-02_01.jpg', 'C-D-1898-01-04_01.jpg', 'E-F-1894-05-01_01.jpg'))
        first, second, third = self.inventory['letters']
        clock = Clock()
        quota = Quota(self.config, clock.time, clock.sleep)
        transcribe(self.store, first, prepare_request(self.inventory, first, self.config), self.config,
                   lambda: FakeTransport([response(document(first['image_ids']))]), quota=quota, sleep=clock.sleep)
        answers = [ServiceError(503, headers={'Retry-After': '5'}) for _ in range(3)]
        success = response(document(second['image_ids']))
        success['usage_metadata'].pop('cached_content_token_count')
        answers.append(success)
        guides = {third['letter_id']: 'Fixture first guide', second['letter_id']: 'Fixture second guide'}
        fake, output, clock = self.run_queue([third, first, second], answers, self.config, guides)
        self.assertEqual(self.store.latest('run_start')['letter_ids'], [third['letter_id'], second['letter_id']])
        self.assertEqual([item['execution'] for item in self.store.results()], ['complete', 'failed', 'complete'])
        self.assertIn('Fixture first guide', fake.calls[0])
        self.assertIn('Fixture second guide', fake.calls[-1])
        self.assertIn('remains pending after Gemini', output)
        self.assertIn(5, clock.waits)
        summary = self.store.latest('run_end')
        self.assertEqual((summary['new_attempts'], summary['completed'], summary['deferred_unavailable']), (4, 1, 1))
        self.assertIsNone(summary['usage']['total'])
        self.assertEqual(summary['reported_usage']['total'], {'tokens': 160, 'attempts': 1})
        self.assertEqual(summary['reported_usage']['cached'], {'tokens': None, 'attempts': 0})
        self.assertEqual(summary['cost_estimates'], {'attempts': 0, 'by_currency': {}})
        self.assertNotIn('costs', summary)
        self.assertIn('Total 160 (1/4 attempts)', output)
        self.assertIn('Cached input unknown (0/4 attempts)', output)
        self.assertIn('Estimated cost unavailable (no rates configured).', output)
        self.assertNotIn('null', output)
        self.assertEqual(read_json(self.config.quota_file)['models']['gemini/' + self.config.model]['attempts'], 5)

    def test_repeated_503s_pause_before_the_next_document(self):
        self.setup_letter(names=tuple(f'{name}-B-1899-05-02_01.jpg' for name in 'ABCD'))
        fake, output, _ = self.run_queue(self.inventory['letters'], [ServiceError(503) for _ in range(3)],
                                         replace(self.config, attempts=1))
        self.assertEqual(len(fake.calls), 3)
        self.assertEqual(self.store.latest('run_end')['not_reached'], 1)
        self.assertIn('unavailable for three consecutive documents', output)

    def test_retry_approval_applies_to_only_one_interrupted_letter(self):
        self.setup_letter(names=('A-B-1899-05-02_01.jpg', 'C-D-1900-01-04_01.jpg'))
        first, second = self.inventory['letters']
        clock = Clock()
        quota = Quota(self.config, clock.time, clock.sleep)
        for letter in self.inventory['letters']:
            with self.assertRaises(KeyboardInterrupt):
                transcribe(self.store, letter, prepare_request(self.inventory, letter, self.config), self.config,
                           lambda: FakeTransport([KeyboardInterrupt()]), quota=quota, sleep=clock.sleep)

        fake = FakeTransport([response(document(first['image_ids']))])
        args = parser().parse_args(['--store', str(self.store.root), 'transcribe',
                                    '--pending-letter', first['letter_id'], '--pending-letter', second['letter_id'],
                                    '--output', str(self.root / 'exports')])
        with patch('correspondence.cli.load_config', return_value=self.config), \
                patch('correspondence.cli.Gemini', return_value=fake), \
                patch('correspondence.cli.api_key', return_value='synthetic-unused-key'), \
                patch('correspondence.cli.transcribe', side_effect=lambda *a, **kw: transcribe(
                    *a, **kw, quota=quota, sleep=clock.sleep)), \
                patch('sys.stdout', new_callable=StringIO), self.assertRaises(InterruptedRequest) as caught:
            run(args, retry_interrupted_ids={first['letter_id']})
        self.assertEqual(caught.exception.letter_id, second['letter_id'])
        self.assertEqual(len(fake.calls), 1)
        active = self.store.current_results()
        self.assertEqual(active[first['letter_id']]['execution'], 'complete')
        self.assertEqual(active[second['letter_id']]['execution'], 'interrupted')
