import os
from unittest.mock import patch
from django.test import SimpleTestCase
from image_safety import timing

class ImageConfirmationTimingTests(SimpleTestCase):
 def test_disabled_records_nothing_and_does_not_observe_arguments(self):
  @timing.timed('approval')
  def work(secret):return secret
  with patch.dict(os.environ,{},clear=True),patch.object(timing._log,'info')as log:
   self.assertEqual(work('synthetic-secret'),'synthetic-secret');log.assert_not_called()
 def test_allowlist_only_duration_and_outcome_even_on_error(self):
  @timing.timed('completion')
  def work(secret):raise ValueError(secret)
  with timing.capture()as records:
   with self.assertRaises(ValueError):work('synthetic-secret-url-and-bytes')
  self.assertEqual(set(records[0]),{'span','duration_ms','outcome'});self.assertEqual(records[0]['outcome'],'error');self.assertNotIn('secret',str(records))
  with self.assertRaises(ValueError):
   with timing.span('https://secret.test'):pass
 def test_optin_logger_has_only_fixed_name_duration_and_status(self):
  with patch.dict(os.environ,{'IMAGE_CONFIRMATION_TIMING_ENABLED':'true'}),patch.object(timing._log,'info')as log:
   with timing.span('approval'):pass
  args=log.call_args.args;self.assertEqual(args[1],'approval');self.assertIsInstance(args[2],float);self.assertEqual(args[3],'ok')

 def test_real_info_record_is_emitted_and_failure_never_changes_work(self):
  import logging
  records=[]
  class Handler(logging.Handler):
   def emit(self,record):records.append(record)
  handler=Handler();timing._log.addHandler(handler)
  try:
   with patch.dict(os.environ,{'IMAGE_CONFIRMATION_TIMING_ENABLED':'true'}):
    with timing.span('approval'):pass
   self.assertEqual(len(records),1);self.assertEqual(records[0].levelno,logging.INFO)
   self.assertIn('span=approval',records[0].getMessage())
  finally:timing._log.removeHandler(handler)
  @timing.timed('approval')
  def succeeds():return 'original result'
  @timing.timed('completion')
  def fails():raise ValueError('original failure')
  with patch.dict(os.environ,{'IMAGE_CONFIRMATION_TIMING_ENABLED':'true'}),patch.object(timing._log,'info',side_effect=OSError('synthetic emission failure')):
   self.assertEqual(succeeds(),'original result')
   with self.assertRaisesMessage(ValueError,'original failure'):fails()
