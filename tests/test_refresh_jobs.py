from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
import refresh_jobs as jobs

class PublicFeed(TestCase):
    def test_public_only(self):
        row=dict(id='123',name='fixture',company=dict(identifier='Example'),location=dict(country='in'),active=True,visibility='PUBLIC',releasedDate='',applyUrl='',postingUrl='',jobAd={},experienceLevel={},typeOfEmployment={})
        with patch.object(jobs,'APPROVED',{'x-123':('Example',jobs.digest(row))}):
            self.assertEqual(jobs.inspect_post('x-123',row),'confirmed')
            for changes in [dict(active=False),dict(visibility='INTERNAL'),dict(id='456'),dict(name='changed'),dict(jobAd={'revision':2}),dict(location={'country':'us'})]:
                self.assertEqual(jobs.inspect_post('x-123',row|changes),'hidden')
    def test_unavailable(self):
        for code,state in [(404,'hidden'),(410,'hidden'),(403,'unknown'),(500,'unknown')]:
            def fail(path):
                raise HTTPError(path,code,'fixture',{},None)
            self.assertEqual(set(jobs.collect(fail)['states'].values()),{state})
