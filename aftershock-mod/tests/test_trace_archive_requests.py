from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from trace_archive_requests import parse
from a32_draw_states import collect


class TraceTests(unittest.TestCase):
    def test_descriptor_reuse_and_only_first_read_after_seek(self):
        lines=["sys_fs_open(): fd=4, Regular file, '/dev_hdd0/install2/infamous2.psarc_s', Mode:",
               'sys_fs_lseek(fd=4, offset=0x100, whence=0x0, pos=*0x1)',
               'sys_fs_read(fd=4, buf=*0x1000, nbytes=0x40, nread=*0x2)',
               'sys_fs_read(fd=4, buf=*0x2000, nbytes=0x40, nread=*0x2)',
               'sys_fs_close(fd=4)',
               "sys_fs_open(): fd=4, Regular file, '/other.bin', Mode:",
               'sys_fs_lseek(fd=4, offset=0x100, whence=0x0, pos=*0x1)',
               'sys_fs_read(fd=4, buf=*0x3000, nbytes=0x40, nread=*0x2)']
        result=parse(lines,{2:[('/C18.xpp',0x120,0x180)]})
        self.assertEqual(len(result['absolute_seek_read_requests']),1)
        read=result['absolute_seek_read_requests'][0]
        self.assertEqual(read['overlapping_entries'],['/C18.xpp'])
        self.assertFalse(read['read_success_or_actual_count_verified'])

    def test_relative_seek_does_not_invent_absolute_position(self):
        lines=["sys_fs_open(): fd=4, Regular file, '/infamous2.psarc_s', Mode:",
               'sys_fs_lseek(fd=4, offset=0x100, whence=0x1, pos=*0x1)',
               'sys_fs_read(fd=4, buf=*0x1000, nbytes=0x40, nread=*0x2)']
        self.assertEqual(parse(lines,{})['absolute_seek_read_requests'],[])

    def test_render_state_snapshot_does_not_change_with_later_writes(self):
        commands=[dict(index=0,command=0x40324,argument=0x1010101),
                  dict(index=1,command=0x41808,argument=0),
                  dict(index=2,command=0x40324,argument=0),
                  dict(index=3,command=0x41808,argument=0)]
        result=collect(commands,{1,3})
        self.assertEqual(result[1]['color_mask'],0x1010101)
        self.assertEqual(result[3]['color_mask'],0)


if __name__=='__main__':unittest.main()
