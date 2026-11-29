"""Opt-in fixed-name spans. Never records arguments, IDs, payloads or errors.

Works in Django and the independent host safety process. Nested spans overlap;
measurements are attribution, not an additive total. Disabled by default.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import logging
import os
from time import perf_counter_ns

SPANS=frozenset({
 'approval','completion','editor_state','release_snapshot','release_bind','release_total',
 'materialize_total','materialize_variant','materialize_verify','readiness','projection','projection_catalog',
 'bridge_reserve','bridge_activate','bridge_checksum','bridge_authorize','bridge_authorize_many',
 'anchor_total','anchor_repository','anchor_read','anchor_create','anchor_list','anchor_version',
 'borg_info','borg_list','borg_create','borg_extract','borg_other',
})
_sink=ContextVar('image_confirmation_timing_sink',default=None)
_log=logging.getLogger('kn.image_confirmation_timing')
# Independent host process has no Django/root INFO configuration.
_log.setLevel(logging.INFO)
_log.propagate=False
if not _log.handlers:
 _handler=logging.StreamHandler()
 _handler.setFormatter(logging.Formatter('%(message)s'))
 _log.addHandler(_handler)

@contextmanager
def capture():
 records=[];token=_sink.set(records)
 try:yield records
 finally:_sink.reset(token)

@contextmanager
def span(name):
 if name not in SPANS:raise ValueError('Unknown timing span')
 records=_sink.get();active=records is not None or os.getenv('IMAGE_CONFIRMATION_TIMING_ENABLED','').casefold()=='true'
 if not active:
  yield;return
 start=perf_counter_ns();outcome='ok'
 try:yield
 except BaseException:
  outcome='error';raise
 finally:
  try:
   record=dict(span=name,duration_ms=round((perf_counter_ns()-start)/1_000_000,3),outcome=outcome)
   if records is not None:records.append(record)
   else:_log.info('image_confirmation_timing span=%s duration_ms=%.3f outcome=%s',name,record['duration_ms'],outcome)
  except Exception:
   # Diagnostics must never change a committed safety/domain operation's result.
   pass

def timed(name):
 if name not in SPANS:raise ValueError('Unknown timing span')
 def decorator(function):
  @wraps(function)
  def wrapped(*args,**kwargs):
   with span(name):return function(*args,**kwargs)
  return wrapped
 return decorator
